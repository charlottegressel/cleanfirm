"""Report figures and summary KPI table for a project."""
from __future__ import annotations

import os
import pickle

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import Patch

from .finance import Finance, compare_to_reference
from .load import build_load
from .profiles import load_profile
from .runner import central

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9.5,
                     "axes.spines.top": False, "axes.spines.right": False})
REF_COLOR = "#8d99ae"


def _pick(d, sc, X=None, lv="base", cc="base"):
    m = (d.scenario == sc) & (d.level == lv) & (d.costcase == cc)
    if X is not None:
        m &= d.target.round(3) == round(X, 3)
    r = d[m]
    return r.iloc[-1] if len(r) else None


def kpi_table(cfg) -> pd.DataFrame:
    year = cfg["data"]["base_year"]
    d = pd.read_csv(cfg.results_dir() / f"results_{year}.csv")
    fin = Finance(cfg)
    ref = _pick(d, "REF")
    rows = []

    def add(name, label, X, r, lo, hi):
        cmp = compare_to_reference(r, ref, fin) if name != "REF" else {}
        rows.append(dict(
            scenario=name, label=label, matching=X,
            capex_M=r.capex_total / 1e6, capex_net_M=r.capex_net_itc / 1e6, opex_M=r.opex_net / 1e6,
            annual_M=r.annual_cost / 1e6,
            annual_low_M=lo.annual_cost / 1e6 if lo is not None else np.nan,
            annual_high_M=hi.annual_cost / 1e6 if hi is not None else np.nan,
            usd_per_mwh=r.cost_per_mwh, pv_M=r.pv_cost / 1e6,
            premium_pct=cmp.get("cost_premium", np.nan) * 100, npv_savings_M=cmp.get("npv_savings", np.nan) / 1e6,
            roi_pct=cmp.get("roi", np.nan) * 100, payback_yr=cmp.get("payback_years", np.nan),
            cfe_pct=r.hourly_matching * 100, annual_re_pct=r.annual_re_share * 100,
            co2_kt=r.co2_t / 1e3, co2_change_pct=cmp.get("co2_change", np.nan) * 100,
            wind_MW=r.Wcap, solar_MW=r.Scap, batt_MW=r.Pb, batt_MWh=r.Eb, ely_MW=r.Pe, fc_MW=r.Pf,
            h2_MWh=r.Eh, gas_MW=r.G, grid_GWh=r.grid_import_mwh / 1e3, export_GWh=r.export_mwh / 1e3,
            curtail_GWh=r.curtailment_mwh / 1e3,
            fom_M=r.fom / 1e6, fuel_M=r.fuel / 1e6, grid_M=r.grid_cost / 1e6, sales_M=r.sales / 1e6,
            capital_M=(r.annual_cost - r.opex_net) / 1e6))

    add("REF", ref.label, np.nan, ref, _pick(d, "REF", cc="low"), _pick(d, "REF", cc="high"))
    for name, pf in cfg.portfolios().items():
        for X in pf["matching"]:
            r = _pick(d, name, X)
            if r is not None:
                add(name, pf["label"], X, r, _pick(d, name, X, cc="low"), _pick(d, name, X, cc="high"))
    k = pd.DataFrame(rows)
    k.to_csv(cfg.results_dir() / "kpis.csv", index=False)
    return k


def make_all(cfg) -> None:
    year = cfg["data"]["base_year"]
    R, F = cfg.results_dir(), cfg.figures_dir()
    d = pd.read_csv(R / f"results_{year}.csv")
    K = kpi_table(cfg)
    pfs = cfg.portfolios()
    col = {n: p.get("color", "#888888") for n, p in pfs.items()}; col["REF"] = REF_COLOR
    cen = [("REF", np.nan)] + [(n, central(p)) for n, p in pfs.items()]
    rows = [K[K.scenario == "REF"].iloc[0]] + [K[(K.scenario == n) & (K.matching.round(3) == round(X, 3))].iloc[0] for n, X in cen[1:]]
    lab = ["Reference\n" + cfg["reference"].get("type", "")] + [
        f"{n}\n{pfs[n].get('short_label', '')}".strip() + f"\n{X:.0%} CFE" for n, X in cen[1:]]
    ref = rows[0]

    # 1 annual cost ------------------------------------------------------------
    fig, ax = plt.subplots(figsize=(8.5, 4.4))
    for i, k in enumerate(rows):
        y0 = 0
        for name, v, c in [("Capital (annualized)", k.capital_M, "#1d3557"), ("Fixed O&M", k.fom_M, "#457b9d"),
                           ("Fuel", k.fuel_M, "#e76f51"), ("Grid energy & demand", k.grid_M, "#f4a261")]:
            ax.bar(i, v, bottom=y0, color=c, width=0.6, label=name if i == 0 else None); y0 += v
        ax.bar(i, -k.sales_M, color="#8ab17d", width=0.6, label="Export revenue" if i == 0 else None)
        if not np.isnan(k.annual_low_M):
            ax.errorbar(i, k.annual_M, yerr=[[k.annual_M - k.annual_low_M], [k.annual_high_M - k.annual_M]],
                        fmt="D", color="k", ms=5, capsize=5)
        ax.text(i + 0.33, k.annual_M, f"${k.annual_M:.0f}M\n${k.usd_per_mwh:.0f}/MWh", va="center", fontsize=8)
    ax.axhline(ref.annual_M, ls="--", color="grey", lw=1)
    ax.set_xticks(range(len(rows))); ax.set_xticklabels(lab, fontsize=7.5)
    ax.set_ylabel("Annual cost of supply, $M/yr"); ax.legend(fontsize=7.5, ncol=3, frameon=False, loc="upper left")
    ax.set_title("Annual cost of supplying the asset (base case); bars = low/high cost cases", fontsize=10)
    plt.tight_layout(); plt.savefig(F / "fig_annual_cost.png", dpi=200); plt.close()

    # 2 cost vs hourly matching -----------------------------------------------
    fig, ax = plt.subplots(figsize=(7.5, 4))
    for n, p in pfs.items():
        x = K[K.scenario == n].sort_values("matching")
        ax.plot(x.matching * 100, x.usd_per_mwh, "o-", color=col[n], lw=2, label=f"{n} {p['label']}")
    ax.axhline(ref.usd_per_mwh, color=REF_COLOR, ls="--", label="Reference")
    ax.set_xlabel("Hourly (24/7) clean matching, %"); ax.set_ylabel("Cost of supply, $/MWh consumed")
    ax.legend(fontsize=7.5, frameon=False); ax.set_title("Cost of supply versus 24/7 clean-energy matching", fontsize=10)
    plt.tight_layout(); plt.savefig(F / "fig_matching.png", dpi=200); plt.close()

    # 3 cost vs CO2 (trade-off) -------------------------------------------------
    fig, ax = plt.subplots(figsize=(7.5, 4))
    ax.scatter([ref.co2_kt], [ref.usd_per_mwh], s=80, color=REF_COLOR, zorder=3, label="Reference")
    for n in pfs:
        x = K[K.scenario == n].sort_values("matching")
        ax.plot(x.co2_kt, x.usd_per_mwh, "o-", color=col[n], label=n)
        for _, r in x.iterrows():
            ax.annotate(f"{r.matching:.0%}", (r.co2_kt, r.usd_per_mwh), xytext=(4, 3), textcoords="offset points", fontsize=7)
    ax.set_xlabel("CO2, kt/yr"); ax.set_ylabel("Cost of supply, $/MWh"); ax.legend(fontsize=7.5, frameon=False)
    ax.set_title("Cost versus emissions (labels: 24/7 matching)", fontsize=10)
    plt.tight_layout(); plt.savefig(F / "fig_cost_co2.png", dpi=200); plt.close()

    # 4 load-level sensitivity ---------------------------------------------------
    lv = cfg.get("analysis", {}).get("levels", [])
    if len(lv) > 1:
        prof = load_profile(cfg, year)
        loads = [build_load(cfg, prof, l) for l in lv]
        xl = [f"{l}\n{D_.mean():.0f} MW avg, {D_.max():.0f} peak" for l, D_ in zip(lv, loads)]
        fig, ax = plt.subplots(figsize=(7, 3.8))
        for n, X in cen:
            y = [(_pick(d, n, None if n == "REF" else X, lv=l)) for l in lv]
            y = [r.cost_per_mwh if r is not None else np.nan for r in y]
            ax.plot(range(len(lv)), y, "o-", color=col[n], lw=2, label="Reference" if n == "REF" else n)
        ax.set_xticks(range(len(lv))); ax.set_xticklabels(xl, fontsize=8)
        ax.set_ylabel("$/MWh"); ax.legend(fontsize=8, frameon=False)
        ax.set_title("Sensitivity to the load profile (central matching level)", fontsize=10)
        plt.tight_layout(); plt.savefig(F / "fig_load_level.png", dpi=200); plt.close()

    # 5 tornado -----------------------------------------------------------------
    tor = cfg.get("analysis", {}).get("tornado", {}).get("portfolios", [])
    files = [(a, R / f"tornado_{a}.csv") for a in tor if os.path.exists(R / f"tornado_{a}.csv")]
    if files:
        fig, axs = plt.subplots(1, len(files), figsize=(5.2 * len(files), 4.2), squeeze=False)
        for ax, (a, f) in zip(axs[0], files):
            t = pd.read_csv(f); base = t[t.param == "base"].d_lo.iloc[0] / 1e6; t = t[t.param != "base"].copy()
            t["lo"], t["hi"] = t.d_lo / 1e6, t.d_hi / 1e6; t["rng"] = (t.lo - t.hi).abs()
            t = t[t.rng > 0.2].sort_values("rng")
            for i, rr in enumerate(t.itertuples()):
                ax.barh(i, rr.lo - base, left=base, color="#2a9d8f", height=0.6)
                ax.barh(i, rr.hi - base, left=base, color="#e76f51", height=0.6)
            ax.axvline(base, color="k", lw=1); ax.axvline(0, color="grey", ls=":")
            ax.set_yticks(range(len(t))); ax.set_yticklabels(t.label, fontsize=8)
            ax.set_title(f"{a} minus reference", fontsize=9.5)
            ax.set_xlabel("Δ annual cost, $M/yr (<0 = cheaper than reference)", fontsize=8.5)
        axs[0][-1].legend(handles=[Patch(color="#2a9d8f", label="Parameter at low value"),
                                   Patch(color="#e76f51", label="Parameter at high value")], fontsize=7.5, frameon=False)
        plt.tight_layout(); plt.savefig(F / "fig_tornado.png", dpi=200); plt.close()

    # 6 hourly operation ----------------------------------------------------------
    ch = cfg.get("charts", {}); dp = ch.get("dispatch_portfolio")
    if dp and (R / "solutions" / f"{dp}_{central(pfs[dp]):.2f}.pkl").exists():
        (D, p, step), o = pickle.load(open(R / "solutions" / f"{dp}_{central(pfs[dp]):.2f}.pkl", "rb"))
        Wg, Sg = o["Wcap"] * p.wind.values, o["Scap"] * p.solar.values
        weeks = ch.get("dispatch_weeks", [[7, 15], [1, 8]])
        fig, axs = plt.subplots(len(weeks), 1, figsize=(9, 3.1 * len(weeks)), squeeze=False)
        spw = 168 // step
        for ax, (m, dd) in zip(axs[:, 0], weeks):
            st = np.where((p.month == m) & (p.day == dd))[0][0]; sl = slice(st, st + spw); h = np.arange(spw) * step
            ax.fill_between(h, 0, Wg[sl], color="#8ecae6", label="Wind")
            ax.fill_between(h, Wg[sl], Wg[sl] + Sg[sl], color="#ffb703", label="Solar")
            ax.fill_between(h, 0, -o["ch"][sl], color="#2a9d8f", alpha=0.6, label="Battery charging")
            ax.plot(h, D[sl], color="k", lw=1.5, label="Load")
            ax.plot(h, o["dis"][sl] + o["fc"][sl] + o["gas"][sl], color="#264653", lw=1.1, label="Storage / gas output")
            ax.fill_between(h, D[sl] - o["imp"][sl], D[sl], color="#e63946", alpha=0.5, label="Grid import")
            ax.set_ylabel("MW"); ax.set_title(f"{dp}: week starting {m}/{dd}", fontsize=9.5)
        axs[0, 0].legend(fontsize=7, ncol=6, frameon=False, loc="upper left"); axs[-1, 0].set_xlabel("Hour of week")
        plt.tight_layout(); plt.savefig(F / "fig_dispatch_weeks.png", dpi=200); plt.close()

    # 7 load profile ---------------------------------------------------------------
    D = build_load(cfg, load_profile(cfg, year))
    fig, ax = plt.subplots(figsize=(8, 2.6))
    im = ax.imshow(D.reshape(365, 24).T, aspect="auto", cmap="viridis", interpolation="nearest", origin="lower")
    plt.colorbar(im, ax=ax, label="MW", pad=0.01)
    ax.set_ylabel("Hour of day"); ax.set_xlabel("Day of year")
    ax.set_title(f"Load profile: {D.sum() / 1e6:.2f} TWh/yr, peak {D.max():.0f} MW", fontsize=9.5)
    plt.tight_layout(); plt.savefig(F / "fig_load.png", dpi=200); plt.close()

    # 8 portfolio and CO2 ------------------------------------------------------------
    fig, axs = plt.subplots(1, 2, figsize=(10, 3.8))
    x = np.arange(len(rows)); wd = 0.18
    for j, (key, name, c) in enumerate([("wind_MW", "Wind", "#8ecae6"), ("solar_MW", "Solar", "#ffb703"),
                                        ("batt_MW", "Battery", "#2a9d8f"), ("gas_MW", "Gas", "#e76f51")]):
        axs[0].bar(x + (j - 1.5) * wd, [k[key] for k in rows], wd, color=c, label=name)
    axs[0].set_title("Capacity built (MW)", fontsize=9.5); axs[0].legend(fontsize=7.5, frameon=False)
    v = [k.co2_kt for k in rows]
    axs[1].bar(x, v, color=[col[n] for n, _ in cen])
    for i, val in enumerate(v):
        axs[1].text(i, val + max(v) * 0.02, f"{val:.0f}", ha="center", fontsize=7.5)
    axs[1].set_title("CO2 (kt/yr)", fontsize=9.5)
    for ax in axs:
        ax.set_xticks(x); ax.set_xticklabels([l.split("\n")[0] for l in lab], fontsize=8)
    plt.tight_layout(); plt.savefig(F / "fig_portfolio_co2.png", dpi=200); plt.close()

    # 9 weather years -----------------------------------------------------------------
    py = R / "results_years.csv"
    if py.exists():
        yr = pd.read_csv(py)
        years = sorted(set(yr.year) | {int(year)})
        fig, ax = plt.subplots(figsize=(7.5, 3.8)); w_ = 0.8 / len(years)
        for j, y in enumerate(years):
            vals = []
            for n, X in cen:
                r = _pick(d, n, None if n == "REF" else X) if y == int(year) else \
                    (yr[(yr.year == y) & (yr.scenario == n)].iloc[-1] if len(yr[(yr.year == y) & (yr.scenario == n)]) else None)
                vals.append(r.cost_per_mwh if r is not None else np.nan)
            ax.bar(np.arange(len(cen)) + (j - (len(years) - 1) / 2) * w_, vals, w_, label=f"year {y}")
        ax.set_xticks(range(len(cen))); ax.set_xticklabels([l.split("\n")[0] for l in lab], fontsize=8)
        ax.set_ylabel("$/MWh"); ax.legend(frameon=False, fontsize=8); ax.set_title("Robustness across weather years", fontsize=9.5)
        plt.tight_layout(); plt.savefig(F / "fig_years.png", dpi=200); plt.close()
    print(f"figures written to {F}")
