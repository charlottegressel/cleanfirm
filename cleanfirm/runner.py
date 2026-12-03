"""Run a project: reference supply, portfolio matrix, weather years, tornado.

All runs are resumable: each finished run is appended to a CSV and skipped
next time, so long batches can be split across several sessions.
"""
from __future__ import annotations

import os
import pickle

import numpy as np
import pandas as pd

from .fast import aggregate
from .finance import Finance, kpis
from .load import build_load, firm_requirement, load_levels
from .optimize import solve
from .profiles import load_profile
from .reference import backup_cost, reference_supply


def central(pf: dict) -> float:
    m = pf["matching"]
    return pf.get("central", m[len(m) // 2])


def portfolio_kwargs(pf: dict, firm_mw) -> dict:
    off = pf.get("grid", "connected") == "off_grid"
    return dict(techs=pf.get("techs", []), grid_import=not off, grid_export=(not off) and pf.get("export", True),
                grid_charge=(not off) and pf.get("grid_charge", False),
                charge_counts_as_grid=pf.get("charge_counts_as_grid", True),
                charge_off_duty_only=pf.get("charge_off_duty_only", False),
                annual_match=pf.get("annual_match", False),
                firm_mw=firm_mw if pf.get("firm", False) else None,
                fixed_capacities=pf.get("fixed_capacities"))


def run_reference(cfg, year, level="base", cost_case="base", overrides=None, prof=None):
    prof = prof if prof is not None else load_profile(cfg, year)
    c = cfg.costs(cost_case)
    if overrides:
        c.update(overrides)
    D = build_load(cfg, prof, level)
    row = reference_supply(cfg, c, D, prof, Finance(cfg))
    row.update(year=int(year), level=level, costcase=cost_case)
    return row


def run_one(cfg, year, name, matching=None, level="base", cost_case="base", overrides=None, prof=None, step=1):
    pf = cfg.portfolios()[name]
    prof = prof if prof is not None else load_profile(cfg, year)
    fin = Finance(cfg)
    c = cfg.costs(cost_case)
    if overrides:
        c.update(overrides)
    X = central(pf) if matching is None else matching
    D = build_load(cfg, prof, level)
    p, d, w = aggregate(prof, D, step)
    off = pf.get("grid", "connected") == "off_grid"
    o = solve(d, c, p, fin, matching=None if (off and X >= 1) else X, weights=w, dt=step,
              **portfolio_kwargs(pf, firm_requirement(cfg, D)))
    if o["status"] != "ok":
        raise RuntimeError(f"{name} {level} {cost_case} {X}: {o['status']}")
    row = kpis(o, c, d, p, fin, weights=w)
    if pf.get("keep_backup", bool(cfg.asset.get("backup"))):
        bc, ba, bf = backup_cost(cfg, c, float(D.max()), fin)
        row["capex_total"] += bc; row["capex_net_itc"] += bc
        row["fom"] += bf; row["opex_net"] += bf; row["annual_cost"] += ba + bf
        row["pv_cost"] = row["annual_cost"] * fin.PVF; row["cost_per_mwh"] = row["annual_cost"] / row["energy_mwh"]
    row.update(scenario=name, label=pf["label"], year=int(year), level=level, costcase=cost_case, target=X,
               solve_s=o["solve_s"], step=step)
    return row, o, (d, p, step)


def _append(path, row):
    """Append one result row (columns are aligned, so different row types can share a file)."""
    new = pd.DataFrame([row])
    if os.path.exists(path):
        new = pd.concat([pd.read_csv(path), new], ignore_index=True)
    new.to_csv(path, index=False)


def _done(path, keys):
    if not os.path.exists(path):
        return set()
    d = pd.read_csv(path)
    return set(tuple(str(x) for x in r) for r in d[keys].itertuples(index=False))


def matrix_plan(cfg):
    """(name, level, cost_case, matching) runs:
    base level & base costs: every matching level; other cost cases and load
    levels: central matching only. Portfolios can restrict with ``cost_cases`` / ``levels``."""
    an = cfg.get("analysis", {})
    ccs_all = an.get("cost_cases", ["low", "base", "high"])
    lv_all = an.get("levels", load_levels(cfg))
    plan = []
    for name, pf in cfg.portfolios().items():
        for cc in pf.get("cost_cases", ccs_all):
            for X in (pf["matching"] if cc == "base" else [central(pf)]):
                plan.append((name, "base", cc, X))
        for lv in pf.get("levels", lv_all):
            if lv != "base":
                plan.append((name, lv, "base", central(pf)))
    return plan


def run_matrix(cfg, year=None, only=None, step=1, verbose=True):
    year = int(year or cfg["data"]["base_year"])
    R = cfg.results_dir()
    out = R / f"results_{year}.csv"
    sol = R / "solutions"; sol.mkdir(exist_ok=True)
    prof = load_profile(cfg, year)
    plan = matrix_plan(cfg)
    done = _done(out, ["scenario", "level", "costcase", "target"])
    for lv, cc in sorted({(lv, cc) for _, lv, cc, _ in plan} | {("base", "base")}):
        if ("REF", lv, cc, "nan") not in done:
            _append(out, run_reference(cfg, year, lv, cc, prof=prof))
    for name, lv, cc, X in plan:
        if (only and name not in only) or (name, lv, cc, str(X)) in done:
            continue
        row, o, dd = run_one(cfg, year, name, X, lv, cc, prof=prof, step=step)
        _append(out, row)
        if lv == "base" and cc == "base":
            with open(sol / f"{name}_{X:.2f}.pkl", "wb") as f:
                pickle.dump((dd, o), f)
        if verbose:
            print(f"{name:10s} {lv:6s} {cc:5s} match {X:.2f}  ${row['annual_cost']/1e6:7.1f}M/yr  "
                  f"W{row['Wcap']:6.0f} S{row['Scap']:6.0f} B{row['Pb']:5.0f}/{row['Eb']:6.0f} "
                  f"H2 {row['Pf']:4.0f}/{row['Eh']:6.0f} G{row['G']:4.0f}  CFE {row['hourly_matching']:.0%} "
                  f"({row['solve_s']:.0f}s)", flush=True)
    return pd.read_csv(out)


def run_years(cfg, only=None, step=None, verbose=True):
    """Central portfolios for each robustness weather year (``analysis.robustness_step`` sets the time step)."""
    step = step or cfg.get("analysis", {}).get("robustness_step", 1)
    out = cfg.results_dir() / "results_years.csv"
    done = _done(out, ["year", "scenario"])
    for year in cfg["data"].get("robustness_years", []):
        prof = load_profile(cfg, year)
        if (str(year), "REF") not in done:
            _append(out, run_reference(cfg, year, prof=prof))
        for name in cfg.portfolios():
            if (only and name not in only) or (str(year), name) in done:
                continue
            row, _, _ = run_one(cfg, year, name, prof=prof, step=step)
            _append(out, row)
            if verbose:
                print(f"year {year} {name:10s} ${row['annual_cost']/1e6:7.1f}M/yr", flush=True)
    return pd.read_csv(out) if os.path.exists(out) else None


def run_tornado(cfg, step=1, verbose=True):
    """(portfolio - reference) annual cost with one parameter at its low / high value."""
    t = cfg.get("analysis", {}).get("tornado")
    if not t:
        return
    year = int(cfg["data"]["base_year"])
    prof = load_profile(cfg, year)
    lo, hi = cfg.costs("low"), cfg.costs("high")
    for alt in t["portfolios"]:
        out = cfg.results_dir() / f"tornado_{alt}.csv"
        done = _done(out, ["param"])
        ref = lambda ov: run_reference(cfg, year, overrides=ov, prof=prof)["annual_cost"]
        pf = lambda ov: run_one(cfg, year, alt, overrides=ov, prof=prof, step=step)[0]["annual_cost"]
        if ("base",) not in done:
            d0 = pf({}) - ref({})
            _append(out, dict(param="base", label="base", d_lo=d0, d_hi=d0))
        base_pf = pd.read_csv(out).set_index("param").loc["base", "d_lo"] + ref({})
        for p in t["parameters"]:
            if (p["key"],) in done:
                continue
            res = []
            for side in (lo, hi):
                ov = {k: side[k] for k in p.get("keys", [p["key"]])}
                a = base_pf if p.get("reference_only") else pf(ov)
                res.append(a - ref(ov))
            _append(out, dict(param=p["key"], label=p["label"], d_lo=res[0], d_hi=res[1]))
            if verbose:
                print(f"tornado {alt} {p['key']}: {res[0]/1e6:+.1f} / {res[1]/1e6:+.1f} $M", flush=True)
