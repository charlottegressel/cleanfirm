"""Computation layer of the cleanfirm console (no Streamlit code, testable on its own)."""
from __future__ import annotations

import copy
import io
from pathlib import Path

import numpy as np
import pandas as pd

from cleanfirm import Finance, compare_to_reference, kpis, load_config, reference_supply, solve
from cleanfirm.config import Config
from cleanfirm.fast import aggregate
from cleanfirm.load import build_load, firm_requirement
from cleanfirm.reference import backup_cost
from cleanfirm.runner import central, portfolio_kwargs

ROOT = Path(__file__).resolve().parents[1]
PROJECTS = ROOT / "projects"

ASSET_TYPES = {
    "data_center": "Data center (24/7)",
    "industrial": "Industrial / process load",
    "electrolyser": "Electrolyser / P2X",
    "campus": "Campus / commercial",
    "peaker": "Peaking plant duty",
    "other": "Other",
}
REFERENCE_TYPES = {
    "grid": "Grid electricity",
    "grid_backup": "Grid + backup generators",
    "onsite_gas": "On-site gas generation",
    "custom": "User-defined source",
}

# editable cost parameters: key -> (label, unit, group)
COST_PARAMS = {
    "lmp_mult": ("Wholesale price multiplier", "× hourly price", "Grid"),
    "import_adder": ("Grid adders (T&D, retail)", "$/MWh", "Grid"),
    "demand_charge": ("Demand charge on peak import", "$/kW-month", "Grid"),
    "export_share": ("Export value", "share of price", "Grid"),
    "backup_capex": ("Backup generators", "$/kW", "Backup"),
    "backup_fom": ("Backup fixed O&M", "$/kW-yr", "Backup"),
    "gas_capex": ("Gas generation capital cost", "$/kW", "Gas"),
    "gas_fom": ("Gas fixed O&M", "$/kW-yr", "Gas"),
    "gas_vom": ("Gas variable O&M", "$/MWh", "Gas"),
    "heat_rate": ("Heat rate", "MMBtu/MWh", "Gas"),
    "gas_price": ("Delivered gas price", "$/MMBtu", "Gas"),
    "custom_capex": ("User source capital cost", "$/kW of peak", "User source"),
    "custom_fom": ("User source fixed cost", "$/kW-yr", "User source"),
    "custom_var": ("User source energy cost", "$/MWh", "User source"),
    "wind_capex": ("Wind capital cost", "$/kW", "Wind & solar"),
    "wind_fom": ("Wind fixed O&M", "$/kW-yr", "Wind & solar"),
    "solar_capex": ("Solar capital cost", "$/kWac", "Wind & solar"),
    "solar_fom": ("Solar fixed O&M", "$/kWac-yr", "Wind & solar"),
    "bat_p": ("Battery power cost", "$/kW", "Battery"),
    "bat_e": ("Battery energy cost", "$/kWh", "Battery"),
    "bat_fom_frac": ("Battery fixed O&M", "share of capex/yr", "Battery"),
    "bat_rte": ("Battery round-trip efficiency", "0–1", "Battery"),
    "bat_life": ("Battery life", "years", "Battery"),
    "bat_itc": ("Storage tax credit", "0–1", "Battery"),
    "ely_capex": ("Electrolyzer cost", "$/kW", "Hydrogen"),
    "ely_eff": ("Electrolyzer efficiency", "0–1", "Hydrogen"),
    "fc_capex": ("Fuel-cell cost", "$/kW", "Hydrogen"),
    "fc_eff": ("Fuel-cell efficiency", "0–1", "Hydrogen"),
    "h2s_capex": ("Hydrogen storage cost", "$/kWh-H2", "Hydrogen"),
    "h2_itc": ("Hydrogen storage tax credit", "0–1", "Hydrogen"),
    "cap_price": ("Capacity price (firm deficit)", "$/kW-yr", "Market"),
}


def list_projects() -> dict:
    out = {}
    for p in sorted(PROJECTS.glob("*/config.yaml")):
        if p.parent.name.startswith("_"):
            continue
        try:
            out[p.parent.name] = load_config(p)
        except Exception:
            pass
    return out


def cost_table(cfg) -> pd.DataFrame:
    b, lo, hi = cfg.costs("base"), cfg.costs("low"), cfg.costs("high")
    return pd.DataFrame([dict(group=g, parameter=l, unit=u, key=k, low=lo[k], base=b[k], high=hi[k])
                         for k, (l, u, g) in COST_PARAMS.items()])


def costs_from_table(cfg, table, case, accreditation, emissions) -> dict:
    c = cfg.costs("base")
    for _, r in table.iterrows():
        c[r["key"]] = float(r[case])
    c["acc"] = dict(accreditation)
    c["gas_co2_t_per_mwh"] = emissions["gas_t_per_mwh"]
    c["grid_co2"] = emissions["grid_t_per_mwh"]
    c["custom_co2"] = emissions.get("custom_t_per_mwh", 0.0)
    return c


def working_config(cfg, asset=None, reference=None, portfolios=None, finance=None) -> Config:
    d = copy.deepcopy(dict(cfg))
    for k, v in (("asset", asset), ("reference", reference), ("portfolios", portfolios), ("finance", finance)):
        if v is not None:
            d[k] = v
    return Config(d, cfg.root)


# ------------------------------------------------------------------ inputs
PROFILE_COLUMNS = ["solar", "wind", "lmp", "month", "hour", "day"]


def read_site_csv(file) -> pd.DataFrame:
    df = pd.read_csv(file)
    missing = [c for c in PROFILE_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"missing columns: {missing}")
    if len(df) != 8760:
        raise ValueError(f"expected 8,760 rows, found {len(df)}")
    return df[PROFILE_COLUMNS]


def read_load_csv(file) -> np.ndarray:
    df = pd.read_csv(file)
    col = "mw" if "mw" in df.columns else df.columns[-1]
    v = pd.to_numeric(df[col], errors="coerce").fillna(0).values
    if len(v) != 8760:
        raise ValueError(f"expected 8,760 rows, found {len(v)}")
    return np.clip(v, 0, None)


def load_csv_bytes(D) -> bytes:
    idx = pd.date_range("2025-01-01", periods=8760, freq="h")
    return pd.DataFrame({"hour_of_year": np.arange(1, 8761), "month": idx.month, "day": idx.day,
                         "hour": idx.hour, "mw": D}).to_csv(index=False).encode()


# ------------------------------------------------------------------ solving
def run_all(cfg, prof, D, costs: dict, step=2, progress=None):
    """Reference + every (portfolio, matching level, cost case). Returns (runs, solutions)."""
    fin = Finance(cfg)
    p, d, w = aggregate(prof, D, step)
    firm = firm_requirement(cfg, D)
    rows, sols = [], {}
    for cc, c in costs.items():
        r = reference_supply(cfg, c, D, prof, fin); r.update(costcase=cc); rows.append(r)
    jobs = [(n, X, cc) for n, pf in cfg.portfolios().items() for X in pf["matching"] for cc in costs
            if cc == "base" or X == central(pf)]
    for i, (n, X, cc) in enumerate(jobs):
        pf, c = cfg.portfolios()[n], costs[cc]
        off = pf.get("grid", "connected") == "off_grid"
        o = solve(d, c, p, fin, matching=None if (off and X >= 1) else X, weights=w, dt=step,
                  **portfolio_kwargs(pf, firm))
        if progress:
            progress((i + 1) / len(jobs), f"{n} · {X:.0%} matching · {cc} costs")
        if o["status"] != "ok":
            rows.append(dict(scenario=n, label=pf["label"], target=X, costcase=cc, status="infeasible"))
            continue
        r = kpis(o, c, d, p, fin, weights=w)
        if pf.get("keep_backup", bool(cfg.asset.get("backup"))):
            bc, ba, bf = backup_cost(cfg, c, float(D.max()), fin)
            r["capex_total"] += bc; r["capex_net_itc"] += bc; r["fom"] += bf; r["opex_net"] += bf
            r["annual_cost"] += ba + bf; r["pv_cost"] = r["annual_cost"] * fin.PVF
            r["cost_per_mwh"] = r["annual_cost"] / r["energy_mwh"]
        r.update(scenario=n, label=pf["label"], target=X, costcase=cc, status="ok")
        rows.append(r)
        if cc == "base":
            sols[(n, X)] = (d, o, p, step)
    return pd.DataFrame(rows), sols


def summary_table(res: pd.DataFrame, finance: dict) -> pd.DataFrame:
    fin = Finance({"finance": finance})
    ok = res[res["status"].fillna("ok") != "infeasible"] if "status" in res else res
    ref = ok[(ok.scenario == "REF") & (ok.costcase == "base")].iloc[0]
    out = []
    groups = [("REF", np.nan)] + [(n, X) for (n, X) in ok[ok.scenario != "REF"][["scenario", "target"]].drop_duplicates().itertuples(index=False)]
    for n, X in groups:
        g = ok[(ok.scenario == n) & ((ok.target == X) if n != "REF" else True)]
        r = g[g.costcase == "base"]
        if not len(r):
            continue
        r = r.iloc[0]
        lo, hi = g[g.costcase == "low"].annual_cost, g[g.costcase == "high"].annual_cost
        cmp = compare_to_reference(r, ref, fin) if n != "REF" else {}
        out.append({
            "Option": n, "Description": r.label, "24/7 matching": "—" if n == "REF" else f"{X:.0%}",
            "Wind (MW)": r.Wcap, "Solar (MW)": r.Scap, "Battery (MW)": r.Pb, "Battery (MWh)": r.Eb,
            "Electrolyzer (MW)": r.Pe, "Fuel cell (MW)": r.Pf, "H2 storage (MWh)": r.Eh, "Gas (MW)": r.G,
            "Investment ($M)": r.capex_total / 1e6, "Investment after ITC ($M)": r.capex_net_itc / 1e6,
            "Operating cost ($M/yr)": r.opex_net / 1e6, "Annual cost ($M/yr)": r.annual_cost / 1e6,
            "Annual cost low ($M/yr)": lo.iloc[0] / 1e6 if len(lo) else np.nan,
            "Annual cost high ($M/yr)": hi.iloc[0] / 1e6 if len(hi) else np.nan,
            "Cost of supply ($/MWh)": r.cost_per_mwh,
            "Premium vs reference (%)": cmp.get("cost_premium", np.nan) * 100,
            "NPV vs reference ($M)": cmp.get("npv_savings", np.nan) / 1e6,
            "Payback (yr)": cmp.get("payback_years", np.nan),
            "24/7 clean share (%)": r.hourly_matching * 100, "Annual RE share (%)": r.annual_re_share * 100,
            "CO2 (kt/yr)": r.co2_t / 1e3, "CO2 change (%)": cmp.get("co2_change", np.nan) * 100,
            "Grid imports (GWh)": r.grid_import_mwh / 1e3, "Exports (GWh)": r.export_mwh / 1e3,
            "Curtailment (GWh)": r.curtailment_mwh / 1e3,
            "_capital": (r.annual_cost - r.opex_net) / 1e6, "_fom": r.fom / 1e6, "_fuel": r.fuel / 1e6,
            "_grid": r.grid_cost / 1e6, "_sales": r.sales / 1e6, "_x": X,
        })
    return pd.DataFrame(out)


def hourly_frame(sol) -> pd.DataFrame:
    d, o, p, step = sol
    return pd.DataFrame({"step": np.arange(len(d)), "month": p["month"], "hour": p["hour"], "load_mw": d,
                         "wind_mw": o["Wcap"] * p["wind"], "solar_mw": o["Scap"] * p["solar"],
                         "battery_charge_mw": o["ch"], "battery_discharge_mw": o["dis"], "battery_soc_mwh": o["soc"],
                         "electrolyzer_mw": o["el"], "fuel_cell_mw": o["fc"], "gas_mw": o["gas"],
                         "grid_import_mw": o["imp"], "grid_charging_mw": o["chg"], "export_mw": o["exp"],
                         "price_usd_mwh": p["lmp"]})


def excel_report(summary, runs, assumptions: dict, hourly) -> bytes:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        summary[[c for c in summary.columns if not c.startswith("_")]].to_excel(xw, sheet_name="Summary", index=False)
        runs.to_excel(xw, sheet_name="All runs", index=False)
        pd.DataFrame([(k, str(v)) for k, v in assumptions.items()], columns=["Assumption", "Value"]).to_excel(
            xw, sheet_name="Assumptions", index=False)
        if hourly is not None:
            hourly.to_excel(xw, sheet_name="Hourly operation", index=False)
    return buf.getvalue()
