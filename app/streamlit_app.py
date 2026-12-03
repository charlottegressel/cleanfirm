"""cleanfirm console: can this asset run on renewables?

Run from the repository root:   streamlit run app/streamlit_app.py
(or run this file with Python: it relaunches itself with Streamlit)
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

if __name__ == "__main__":
    from streamlit.runtime.scriptrunner import get_script_run_ctx
    if get_script_run_ctx() is None:                        # started with plain "python"
        from streamlit.web import cli as stcli
        sys.argv = ["streamlit", "run", str(Path(__file__).resolve()), "--theme.base", "dark",
                    "--theme.primaryColor", "#ffb000", "--theme.backgroundColor", "#0b1220",
                    "--theme.secondaryBackgroundColor", "#121c2e", "--theme.textColor", "#d5dde8"]
        sys.exit(stcli.main())

import copy

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import streamlit as st

import engine as E
import style as U
from cleanfirm import load_profile
from cleanfirm.load import build_load

st.set_page_config(page_title="Renewable Portfolio Design for Large Loads", layout="wide", initial_sidebar_state="expanded")
st.markdown(U.CSS, unsafe_allow_html=True)
U.mpl()
TECHS = ["wind", "solar", "battery", "hydrogen", "gas"]
SEASONS = {"winter": [12, 1, 2], "spring": [3, 4, 5], "summer": [6, 7, 8], "fall": [9, 10, 11]}
PALETTE = ["#2ec4b6", "#3a86ff", "#8338ec", "#fb8500", "#ff006e", "#8ac926", "#ffbe0b"]


def fig_out(fig):
    st.pyplot(fig, width="stretch")
    plt.close(fig)


def note(txt):
    st.markdown(f'<div class="note">{txt}</div>', unsafe_allow_html=True)


# =================================================================== sidebar
projects = E.list_projects()
if not projects:
    st.error("No project found in projects/ (see docs/new_project.md)."); st.stop()
with st.sidebar:
    st.markdown(U.logo_card(), unsafe_allow_html=True)
    st.markdown("### Project")
    pname = st.selectbox("Defaults loaded from", list(projects), format_func=lambda k: projects[k]["name"])
    cfg = projects[pname]
    st.markdown("### Site data")
    src = st.radio("Hourly wind / solar / price", ["Project data", "Upload site file"], label_visibility="collapsed")
    if src == "Project data":
        years = sorted(int(y) for y in cfg["data"]["profiles"])
        year = st.selectbox("Weather year", years, index=years.index(int(cfg["data"]["base_year"])))
        prof = load_profile(cfg, year)
    else:
        st.download_button("Site-file template", load_profile(cfg, cfg["data"]["base_year"]).to_csv(index=False),
                           "site_template.csv", "text/csv")
        up = st.file_uploader("8,760 rows: solar, wind, lmp, month, hour, day", type="csv")
        if up is None:
            st.info("Waiting for a site file."); st.stop()
        try:
            prof = E.read_site_csv(up)
        except ValueError as e:
            st.error(f"Site file: {e}"); st.stop()
    st.markdown("### Solver")
    step = st.select_slider("Time step", options=[1, 2, 3], value=2,
                            format_func=lambda s: {1: "1 h · exact", 2: "2 h · fast", 3: "3 h · quick look"}[s])
    st.caption("Coarser steps solve much faster (demo: ~1–2 % from hourly at 2 h). Use 1 h for numbers you report.")
    st.markdown("---")
    st.caption("cleanfirm · open toolkit · MIT licence")

st.markdown(U.app_header("Least-Cost Renewable Portfolio Design for Large Loads",
                         "Hourly techno-economic optimization of wind, solar, storage and hydrogen against a reference supply"),
            unsafe_allow_html=True)
st.markdown(U.console_bar("CLEANFIRM <b>//</b> RENEWABLE SUPPLY CONSOLE",
                          [(f"WIND CF {prof.wind.mean():.0%}", True), (f"SOLAR CF {prof.solar.mean():.0%}", True),
                           (f"PRICE ${prof.lmp.mean():.0f}/MWh", True), (f"STEP {step} H", step == 1)]),
            unsafe_allow_html=True)
tabs = st.tabs(["01 · Asset", "02 · Reference", "03 · Portfolios", "04 · Costs", "05 · Results", "Notes"])

# =================================================================== asset
with tabs[0]:
    A = copy.deepcopy(cfg.asset)
    L = A["load"]
    c1, c2, c3 = st.columns(3)
    types = list(E.ASSET_TYPES)
    A["type"] = c1.selectbox("Asset type", types, index=types.index(A.get("type", "other")) if A.get("type") in types else len(types) - 1,
                             format_func=lambda k: E.ASSET_TYPES[k])
    carriers = ["electricity", "natural gas", "heat", "other"]
    A["energy_carrier"] = c2.selectbox("Energy it consumes today", carriers,
                                       index=carriers.index(A.get("energy_carrier", "electricity")) if A.get("energy_carrier") in carriers else 0)
    modes = {"flat": "Constant demand ± daily / seasonal swing", "shape": "Monthly × hourly shape",
             "windows": "Operating hours in time windows", "csv": "Hourly CSV (8,760 rows)"}
    mode = c3.selectbox("Load profile", list(modes), index=list(modes).index(L["type"]) if L["type"] in modes else 0,
                        format_func=lambda k: modes[k])
    if A["energy_carrier"] != "electricity":
        note("The portfolios supply <b>electricity</b>. For an asset that burns fuel today, enter the electric load it "
             "would have once electrified (e.g. heat demand ÷ heat-pump COP), and choose the matching reference in tab 02.")
    if mode == "flat":
        a, b, c, d = st.columns(4)
        L = dict(type="flat", mw=a.number_input("Average demand (MW)", 0.1, 20000.0, float(L.get("mw", 100)), 10.0),
                 diurnal_amplitude=b.slider("Daily swing (±)", 0.0, 0.5, float(L.get("diurnal_amplitude", 0.04)), 0.01),
                 diurnal_peak_hour=b.slider("Daily peak hour", 0, 23, int(L.get("diurnal_peak_hour", 15))),
                 seasonal_amplitude=c.slider("Seasonal swing (±)", 0.0, 0.5, float(L.get("seasonal_amplitude", 0.05)), 0.01),
                 seasonal_peak_month=c.slider("Seasonal peak month", 1, 12, int(L.get("seasonal_peak_month", 7))))
        D = build_load(E.working_config(cfg, asset={**A, "load": L}), prof)
    elif mode == "shape":
        mw = st.number_input("Base demand (MW)", 0.1, 20000.0, float(L.get("mw", 50)), 5.0)
        m0 = L.get("monthly", [1.0] * 12); h0 = L.get("hourly", [1.0] * 24)
        mt = st.data_editor(pd.DataFrame([m0], columns=[f"M{i}" for i in range(1, 13)]), hide_index=True, width="stretch")
        ht = st.data_editor(pd.DataFrame([h0], columns=[f"{i:02d}h" for i in range(24)]), hide_index=True, width="stretch")
        wk = st.slider("Weekend factor", 0.0, 1.5, float(L.get("weekend_factor", 1.0)), 0.05)
        L = dict(type="shape", mw=mw, monthly=[float(x) for x in mt.iloc[0]], hourly=[float(x) for x in ht.iloc[0]], weekend_factor=wk)
        D = build_load(E.working_config(cfg, asset={**A, "load": L}), prof)
    elif mode == "windows":
        left, right = st.columns([1, 1.6], gap="large")
        with left:
            mw = st.number_input("Output while running (MW)", 0.1, 20000.0, float(L.get("mw", 300)), 10.0)
            seasons = L.get("seasons", SEASONS)
            h0 = L.get("hours") or {s: 300 for s in seasons}
            hours = {s: st.number_input(f"{s} hours", 0, len(m) * 744, int(h0.get(s, 0)), 10, key=f"h_{s}") for s, m in seasons.items()}
            rw = st.slider("Bias toward low wind/solar hours", 0.0, 3.0, float(L.get("resource_weight", 1.5)), 0.1)
        with right:
            note("Local standard time, hours inclusive; higher priority fills first.")
            w0 = L.get("windows", {"summer": [[16, 21, 2.0]], "winter": [[6, 9, 2.0]], "spring": [[17, 21, 2.0]], "fall": [[17, 21, 2.0]]})
            wt = st.data_editor(pd.DataFrame([dict(season=s, from_hour=a, to_hour=b, priority=p) for s, ws in w0.items() for a, b, p in ws]),
                                num_rows="dynamic", hide_index=True, width="stretch",
                                column_config={"season": st.column_config.SelectboxColumn(options=list(seasons))})
        win = {s: [[int(r.from_hour), int(r.to_hour), float(r.priority)] for r in wt.dropna().itertuples() if r.season == s] for s in seasons}
        L = dict(type="windows", mw=mw, seasons=seasons, windows=win, hours=hours, resource_weight=rw)
        D = build_load(E.working_config(cfg, asset={**A, "load": L}), prof)
    else:
        st.download_button("CSV template (current profile)", E.load_csv_bytes(build_load(cfg, prof)), "load_template.csv", "text/csv")
        up = st.file_uploader("Hourly load in MW (column 'mw')", type="csv")
        if up is None:
            st.info("Upload a profile or choose another load type."); st.stop()
        try:
            D = E.read_load_csv(up)
        except ValueError as e:
            st.error(str(e)); st.stop()
        L = dict(type="flat", mw=float(D.mean()))          # placeholder: D is passed directly
    a, b, c = st.columns(3)
    fc = a.selectbox("Firm capacity required from portfolio", ["none", "peak", "custom MW"],
                     index=["none", "peak"].index(A.get("firm_capacity", "none")) if A.get("firm_capacity", "none") in ("none", "peak") else 2,
                     help="'peak' = accredited MW equal to peak load × gas accreditation (like-for-like with a firm plant).")
    A["firm_capacity"] = float(b.number_input("Firm MW", 0.0, 20000.0, float(D.max()))) if fc == "custom MW" else fc
    if c.toggle("Backup generators kept in every case", value=bool(A.get("backup"))):
        A["backup"] = dict(fraction=c.number_input("Backup size (× peak)", 0.0, 2.0, float((A.get("backup") or {}).get("fraction", 1.0)), 0.1),
                           life=25)
    else:
        A["backup"] = None
    A["load"] = L
    st.markdown(U.strip([("energy", f"{D.sum() / 1e6:.2f}", "TWh / yr", "flat"), ("average", f"{D.mean():,.0f}", "MW", "flat"),
                         ("peak", f"{D.max():,.0f}", "MW", "flat"), ("load factor", f"{D.mean() / max(D.max(), 1e-9):.0%}", "avg / peak", "flat"),
                         ("hours > 0", f"{int((D > 0).sum()):,}", "h / yr", "flat")]), unsafe_allow_html=True)
    fig, ax = plt.subplots(figsize=(11, 2.3))
    ax.imshow(D.reshape(365, 24).T, aspect="auto", cmap="inferno", interpolation="nearest", origin="lower")
    ax.set_yticks([0, 6, 12, 18, 23]); ax.set_ylabel("hour"); ax.set_xlabel("day of year"); ax.grid(False)
    ax.set_title("LOAD MAP  ·  brighter = higher demand")
    fig_out(fig)
    st.download_button("Export this load profile (CSV)", E.load_csv_bytes(D), "load_profile.csv", "text/csv")

# =================================================================== reference
with tabs[1]:
    Rf = copy.deepcopy(cfg["reference"])
    rtypes = list(E.REFERENCE_TYPES)
    Rf["type"] = st.radio("How would the asset be supplied without the portfolio?", rtypes,
                          index=rtypes.index(Rf.get("type", "grid")), format_func=lambda k: E.REFERENCE_TYPES[k], horizontal=True)
    Rf["label"] = E.REFERENCE_TYPES[Rf["type"]]
    em0 = cfg.get("emissions", {})
    c1, c2, c3 = st.columns(3, gap="large")
    emis = dict(grid_t_per_mwh=c1.number_input("Grid CO2 (t/MWh)", 0.0, 2.0, float(em0.get("grid_t_per_mwh", 0.4)), 0.01),
                gas_t_per_mwh=c2.number_input("Gas generation CO2 (t/MWh)", 0.0, 2.0, float(em0.get("gas_t_per_mwh", 0.48)), 0.01),
                custom_t_per_mwh=c3.number_input("User source CO2 (t/MWh)", 0.0, 2.0, float(em0.get("custom_t_per_mwh", 0.0)), 0.01))
    if Rf["type"] == "onsite_gas":
        Rf["reserve_margin"] = st.slider("Installed margin above peak", 0.0, 0.5, float(Rf.get("reserve_margin", 0.15)), 0.05)
    note({"grid": "All energy bought at the hourly wholesale price × multiplier + grid adders, plus a demand charge on peak load.",
          "grid_backup": "Grid supply as above, plus backup generators (size set in tab 01). Backup is also kept in every portfolio.",
          "onsite_gas": "Dedicated gas generation sized to peak × (1 + margin): capital, fixed O&M, fuel and variable O&M (tab 04 'Gas').",
          "custom": "Any other source: capital $/kW of peak, fixed $/kW-yr and energy $/MWh in tab 04 'User source', CO2 above."}[Rf["type"]])

# =================================================================== portfolios
with tabs[2]:
    note("<b>24/7 matching</b> = share of every MWh consumed that the portfolio supplies from its own clean resources, "
         "hour by hour. Grid energy and gas output count against it. Off-grid portfolios import and export nothing.")
    if "pfs" not in st.session_state or st.session_state.get("pfs_project") != pname:
        st.session_state.pfs = copy.deepcopy(cfg.portfolios()); st.session_state.pfs_project = pname
    pfs = st.session_state.pfs
    if st.button("+ add portfolio"):
        k = f"P{len(pfs) + 1}"
        while k in pfs:
            k += "b"
        pfs[k] = dict(label="New portfolio", techs=["wind", "solar", "battery"], grid="connected", matching=[0.8, 0.9],
                      color=PALETTE[len(pfs) % len(PALETTE)])
    chosen = {}
    for i, (n, pf) in enumerate(list(pfs.items())):
        with st.expander(f"{n}  ·  {pf['label']}", expanded=False):
            a, b, c = st.columns([1, 3, 1])
            inc = a.toggle("include", True, key=f"inc_{n}")
            pf["label"] = b.text_input("name", pf["label"], key=f"lab_{n}")
            if c.button("remove", key=f"rm_{n}"):
                pfs.pop(n); st.rerun()
            c1, c2, c3, c4 = st.columns([2, 1, 1, 1])
            pf["techs"] = c1.multiselect("assets", TECHS, default=[t for t in pf.get("techs", []) if t in TECHS], key=f"te_{n}")
            pf["grid"] = c2.radio("grid", ["connected", "off_grid"], index=0 if pf.get("grid", "connected") == "connected" else 1, key=f"gr_{n}")
            pf["export"] = c3.checkbox("export surplus", pf.get("export", True), key=f"ex_{n}", disabled=pf["grid"] == "off_grid")
            pf["grid_charge"] = c4.checkbox("grid charging", pf.get("grid_charge", False), key=f"gc_{n}", disabled=pf["grid"] == "off_grid")
            txt = st.text_input("24/7 matching levels (0–1, comma-separated)", ", ".join(str(x) for x in pf["matching"]), key=f"m_{n}")
            try:
                pf["matching"] = [float(x) for x in txt.split(",") if x.strip()]
            except ValueError:
                st.error("use numbers such as 0.8, 0.9")
            if pf["grid"] == "off_grid" and "gas" not in pf["techs"] and any(x < 1 for x in pf["matching"]):
                note("Off-grid without gas always reaches 100 % matching; lower levels give the same result.")
            pf["central"] = pf["matching"][len(pf["matching"]) // 2] if pf.get("central") not in pf["matching"] else pf["central"]
            pf.setdefault("color", PALETTE[i % len(PALETTE)])
            if inc and pf["matching"]:
                chosen[n] = copy.deepcopy(pf)
    n_runs = sum(len(p["matching"]) for p in chosen.values())
    st.markdown(U.strip([("portfolios", str(len(chosen)), "selected", "flat"), ("optimizations", str(n_runs), "base case", "flat")]),
                unsafe_allow_html=True)

# =================================================================== costs
with tabs[3]:
    note("Real dollars. <b>base</b> drives the results; <b>low</b> / <b>high</b> give the uncertainty band when enabled. "
         "Only the groups used by the reference and portfolios matter.")
    ct = st.data_editor(E.cost_table(cfg), width="stretch", hide_index=True, disabled=["group", "parameter", "unit", "key"],
                        column_config={"key": None})
    bounds = st.toggle("Also run low and high cost cases (central matching level)", value=False)
    c1, c2 = st.columns(2, gap="large")
    with c1:
        st.markdown("### Finance")
        fin = dict(discount_rate=st.number_input("Real discount rate", 0.0, 0.2, float(cfg["finance"]["discount_rate"]), 0.005, format="%.3f"),
                   horizon_years=st.number_input("Horizon (years)", 5, 60, int(cfg["finance"]["horizon_years"])),
                   replacement_cost_fraction=st.number_input("Replacement cost (× today's)", 0.0, 1.5,
                                                             float(cfg["finance"].get("replacement_cost_fraction", 0.6)), 0.05))
    with c2:
        st.markdown("### Firm-capacity credit")
        A0 = cfg.costs("base")["acc"]
        acc = {k: st.number_input(k.replace("_", " "), 0.0, 1.0, float(A0[k]), 0.05, key=f"acc_{k}")
               for k in ["gas", "battery", "wind", "solar", "fuel_cell"]}
        acc["storage_hours"] = A0.get("storage_hours", 4)
    costs = {cc: E.costs_from_table(cfg, ct, cc, acc, emis) for cc in (["base", "low", "high"] if bounds else ["base"])}

# =================================================================== results
with tabs[4]:
    if st.button("RUN PORTFOLIO OPTIMIZATION", type="primary"):
        work = E.working_config(cfg, asset=A, reference=Rf, portfolios=chosen, finance=fin)
        bar = st.progress(0.0, "initialising solver")
        res, sols = E.run_all(work, prof, D, costs, step, progress=lambda f, t: bar.progress(f, t))
        bar.empty()
        st.session_state.update(res=res, sols=sols, summ=E.summary_table(res, fin), used=chosen, step=step,
                                assumptions=dict(project=cfg["name"], asset_type=A["type"], carrier=A["energy_carrier"],
                                                 reference=Rf["type"], step_hours=step, energy_mwh=float(D.sum()), peak_mw=float(D.max()),
                                                 **{f"cost_{k}": v for k, v in costs["base"].items() if k != "acc"}, **emis, **fin))
    if "summ" not in st.session_state:
        note("Describe the asset (01), its reference supply (02) and the portfolios to test (03), then run."); st.stop()
    S, res, sols, used = st.session_state.summ, st.session_state.res, st.session_state.sols, st.session_state.used
    if "status" in res and (res.status == "infeasible").any():
        st.warning("Some runs were infeasible (e.g. off-grid without enough storage options): " +
                   ", ".join(f"{r.scenario} {r.target:.0%}" for r in res[res.status == "infeasible"].itertuples()))
    ref = S[S.Option == "REF"].iloc[0]
    alts = S[S.Option != "REF"]
    if len(alts):
        best = alts.loc[alts["Cost of supply ($/MWh)"].idxmin()]
        cleanest = alts.loc[alts["CO2 (kt/yr)"].idxmin()]
        st.markdown(U.strip([
            ("reference", f"${ref['Cost of supply ($/MWh)']:.0f}", f"/MWh · {ref['CO2 (kt/yr)']:.0f} kt CO2", "flat"),
            (f"lowest cost · {best.Option} {best['24/7 matching']}", f"${best['Cost of supply ($/MWh)']:.0f}",
             f"{best['Premium vs reference (%)']:+.0f}% vs reference", "down" if best["Premium vs reference (%)"] < 0 else "up"),
            (f"cleanest · {cleanest.Option} {cleanest['24/7 matching']}", f"${cleanest['Cost of supply ($/MWh)']:.0f}",
             f"{cleanest['Premium vs reference (%)']:+.0f}% · CO2 {cleanest['CO2 change (%)']:+.0f}%",
             "down" if cleanest["Premium vs reference (%)"] < 0 else "up")]), unsafe_allow_html=True)

    st.markdown("### Indicator table")
    show = S[[c for c in S.columns if not c.startswith("_")]].set_index(["Option", "24/7 matching"]).T
    for c in show.columns:
        show[c] = ["—" if isinstance(v, float) and np.isnan(v) else (f"{v:,.1f}" if isinstance(v, (int, float, np.floating)) else v)
                   for v in show[c]]
    st.dataframe(show, width="stretch")

    colors = {"REF": U.DIM, **{n: p.get("color", "#888") for n, p in used.items()}}
    keys = list(S.Option + " " + S["24/7 matching"])
    first = ["REF —"] + [f"{n} {p['central']:.0%}" for n, p in used.items()]
    pick = st.multiselect("Shown in the bar charts", keys, default=[k for k in first if k in keys])
    C = S[(S.Option + " " + S["24/7 matching"]).isin(pick)]
    lab = [("REF" if a == "REF" else f"{a}\n{b}") for a, b in zip(C.Option, C["24/7 matching"])]
    g1, g2 = st.columns([1.3, 1], gap="large")
    with g1:
        fig, ax = plt.subplots(figsize=(6.4, 3.9))
        for i, (_, r) in enumerate(C.iterrows()):
            y0 = 0
            for name, k, c in [("capital", "_capital", "#3a5a8c"), ("fixed O&M", "_fom", "#5c7fb0"), ("fuel", "_fuel", U.RED),
                               ("grid energy & demand", "_grid", U.AMBER)]:
                ax.bar(i, r[k], bottom=y0, color=c, width=.55, label=name if i == 0 else None, edgecolor=U.BG, lw=.6); y0 += r[k]
            ax.bar(i, -r["_sales"], color=U.TEAL, width=.55, label="exports" if i == 0 else None, edgecolor=U.BG, lw=.6)
            tot, lo, hi = r["Annual cost ($M/yr)"], r["Annual cost low ($M/yr)"], r["Annual cost high ($M/yr)"]
            if not np.isnan(lo):
                ax.errorbar(i, tot, yerr=[[tot - lo], [hi - tot]], fmt="none", ecolor=U.TEXT, capsize=4, lw=1)
            ax.plot(i, tot, marker="_", ms=26, mew=2.2, color=U.TEXT)
            ax.annotate(f"${r['Cost of supply ($/MWh)']:.0f}/MWh", (i, tot), xytext=(0, 8), textcoords="offset points",
                        ha="center", fontsize=7.5, color=U.TEXT)
        ax.axhline(ref["Annual cost ($M/yr)"], color=U.DIM, ls=(0, (4, 3)), lw=1)
        ax.set_xticks(range(len(C))); ax.set_xticklabels(lab, fontsize=7.5); ax.set_ylabel("$M / yr")
        ax.set_title("ANNUAL COST OF SUPPLY  ·  tick = net total"); ax.legend(fontsize=7, ncol=3, loc="upper left")
        fig_out(fig)
    with g2:
        fig, axs = plt.subplots(2, 1, figsize=(5.2, 3.9), sharex=True)
        cl = [colors.get(o, "#888") for o in C.Option]
        axs[0].bar(range(len(C)), C["Investment ($M)"] / 1e3, color=cl, width=.55); axs[0].set_title("UPFRONT INVESTMENT  ·  $B")
        axs[1].bar(range(len(C)), C["CO2 (kt/yr)"], color=cl, width=.55); axs[1].set_title("CO2  ·  kt / yr")
        axs[1].set_xticks(range(len(C))); axs[1].set_xticklabels(lab, fontsize=7)
        fig.tight_layout(); fig_out(fig)

    fig, axs = plt.subplots(1, 2, figsize=(11, 3.2))
    for n in used:
        x = S[S.Option == n].sort_values("_x")
        axs[0].plot(x["_x"] * 100, x["Cost of supply ($/MWh)"], marker="s", ms=4, lw=1.8, color=colors[n], label=n)
        axs[1].plot(x["CO2 (kt/yr)"], x["Cost of supply ($/MWh)"], marker="s", ms=4, lw=1.8, color=colors[n], label=n)
    axs[0].axhline(ref["Cost of supply ($/MWh)"], color=U.DIM, ls=(0, (4, 3)), lw=1, label="reference")
    axs[1].scatter([ref["CO2 (kt/yr)"]], [ref["Cost of supply ($/MWh)"]], color=U.DIM, s=40, zorder=3, label="reference")
    axs[0].set_xlabel("24/7 matching (%)"); axs[0].set_ylabel("$/MWh"); axs[0].set_title("COST vs 24/7 MATCHING")
    axs[1].set_xlabel("CO2 (kt/yr)"); axs[1].set_title("COST vs EMISSIONS")
    for ax in axs:
        ax.legend(fontsize=7, ncol=3)
    fig.tight_layout(); fig_out(fig)

    st.markdown("### Hourly trace")
    a, b2 = st.columns([2, 1])
    k = a.selectbox("Portfolio", list(sols), format_func=lambda t: f"{t[0]} · {t[1]:.0%} matching")
    wk = b2.number_input("Week of year", 1, 52, 28)
    hf = E.hourly_frame(sols[k]); s_ = sols[k][3]; spw = 168 // s_
    sl = hf.iloc[(wk - 1) * spw: wk * spw]; h = np.arange(len(sl)) * s_
    fig, ax = plt.subplots(figsize=(11, 3.1))
    ax.fill_between(h, 0, sl.wind_mw, color=U.BLUE, alpha=.55, lw=0, label="wind")
    ax.fill_between(h, sl.wind_mw, sl.wind_mw + sl.solar_mw, color=U.AMBER, alpha=.55, lw=0, label="solar")
    ax.fill_between(h, 0, -sl.battery_charge_mw, color=U.TEAL, alpha=.5, lw=0, label="charging")
    ax.step(h, sl.load_mw, where="post", color=U.TEXT, lw=1.3, label="load")
    ax.plot(h, sl.battery_discharge_mw + sl.fuel_cell_mw + sl.gas_mw, color=U.TEAL, lw=1.2, label="storage / gas output")
    ax.fill_between(h, sl.load_mw - sl.grid_import_mw, sl.load_mw, color=U.RED, alpha=.6, lw=0, label="grid import")
    ax.axhline(0, color=U.LINE, lw=1); ax.set_xlabel("hour of week"); ax.set_ylabel("MW")
    ax.legend(fontsize=7, ncol=6, loc="upper left"); ax.set_title(f"WEEK {wk}  ·  {k[0]}")
    fig_out(fig)

    st.markdown("### Export")
    e1, e2 = st.columns(2)
    e1.download_button("Indicator table · CSV", S[[c for c in S.columns if not c.startswith("_")]].to_csv(index=False),
                       "cleanfirm_summary.csv", "text/csv")
    e2.download_button("Workbook · summary, runs, assumptions, hourly", E.excel_report(S, res, st.session_state.assumptions, hf),
                       "cleanfirm_results.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    if st.session_state.step > 1:
        note(f"Solved at {st.session_state.step}-hour steps. Re-run at 1 h for reportable numbers.")

# =================================================================== notes
with tabs[5]:
    st.markdown("### What this console answers")
    st.markdown(
        "**Can this asset be supplied by its own renewables and storage, and at what cost compared with how it would be supplied "
        "otherwise?**\n\n"
        "1. **Asset** – its hourly electricity demand: constant (data centers), shaped (factories), in operating windows "
        "(peaking duty) or uploaded.\n"
        "2. **Reference** – the supply it is compared with: grid, grid + backup, on-site gas, or any user-defined source.\n"
        "3. **Portfolios** – wind, solar, batteries, hydrogen and optional gas firming, grid-connected or off-grid, each "
        "optimized hour by hour at increasing **24/7 matching** targets.\n\n"
        "For each portfolio a linear program sizes and dispatches every asset over a full weather year at least annualized "
        "cost. Results: investment, annual cost, cost per MWh, premium and NPV versus the reference, 24/7 and annual clean "
        "shares, CO2, grid flows and curtailment.\n\n"
        "Method: `docs/methodology.md` · weather-year robustness and tornado sensitivity: command line.")
