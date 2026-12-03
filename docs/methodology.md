# Methodology

This document describes the method implemented in `cleanfirm`. Examples refer to the fictional demo project (`projects/demo_datacenter`). Design choices are discussed in [model_notes.md](model_notes.md), default values in [assumptions_library.md](assumptions_library.md) and configuration keys in [config_reference.md](config_reference.md).

## 1. Question

A developer, a large energy user or a planner wants to know whether an **asset** can be supplied by its own wind, solar and storage, and at what cost compared with its **reference supply**. The answer depends on *when* the asset consumes energy, on the local renewable resource, on the alternative supply and on how strict the clean-energy target is. `cleanfirm` makes each of these explicit and solves the problem hour by hour over a full year.

## 2. Workflow

1. **Asset load** – an 8,760-hour electricity demand profile (Section 3).
2. **Reference supply** – annual cost and emissions of supplying that load conventionally (Section 4).
3. **Portfolios** – for each portfolio and 24/7 matching level, a linear program sizes and dispatches wind, solar, batteries, hydrogen and optional gas, with grid imports/exports if connected (Section 5).
4. **Evaluation** – indicators, comparison with the reference, and sensitivities (Sections 6–7).

## 3. Asset load (`cleanfirm/load.py`)

| Type | Use | Construction |
|---|---|---|
| `flat` | data centers, electrolysers, continuous processes | $D_t = \overline{P}\,[1 + a_d\cos(2\pi(h_t-h^*)/24) + a_s\cos(2\pi(m_t-m^*)/12)]$ |
| `shape` | factories, campuses, commercial loads | $D_t = \overline{P}\cdot f^{month}_{m_t}\cdot f^{hour}_{h_t}$, optional weekend factor |
| `windows` | peaking duty, seasonal or shift-based assets | the asset runs at $\overline{P}$ for a given number of hours per season, placed in time-of-day windows by priority and, within equal priority, in the hours with the least local wind and sun |
| `csv` | anything else | 8,760 values in MW |

The asset's *energy carrier* is recorded for documentation; portfolios supply electricity. An asset that burns fuel today is represented by the electric load it would have once electrified.

Optional:
* **Firm capacity** (`asset.firm_capacity`): accredited MW the portfolio must provide (`peak` = peak load × gas accreditation, or a number). By default none: grid-connected portfolios rely on the grid for reliability; off-grid portfolios serve every hour by construction.
* **Backup generators** (`asset.backup`): sized as a share of peak, costed in the reference and, by default, in every portfolio (they are kept for reliability whatever the supply).
* **Levels**: alternative load profiles for sensitivity (e.g. steady vs. peaky).

## 4. Reference supply (`cleanfirm/reference.py`)

With hourly load $D_t$, price $p_t$ (× `lmp_mult`), grid adder $a$, demand charge $d$ ($/kW-month), energy $E=\sum_t D_t$ and peak $\hat D$:

| Type | Annual cost | CO₂ |
|---|---|---|
| `grid` | $\sum_t D_t(\max(p_t,0)+a) + 12\,d\,\hat D$ | $E\cdot e_{grid}$ |
| `grid_backup` | grid + backup: $\hat D f_b\,(CRF_b\,c_b + FOM_b)$ | $E\cdot e_{grid}$ |
| `onsite_gas` | $\hat D(1+r)(CRF\,c_g + FOM_g) + E\,(HR\cdot p_{gas} + VOM)$ | $E\cdot e_{gas}$ |
| `custom` | $\hat D(CRF\,c_c + FOM_c) + E\,v_c$ | $E\cdot e_c$ |

## 5. Portfolio optimization (`cleanfirm/optimize.py`)

A capacity-expansion linear program with hourly dispatch, solved with HiGHS via `scipy.optimize.linprog`. It decides simultaneously what to build and how to operate it in every hour; because it is linear, the solution is the global least-cost one for the inputs.

**Variables.** Capacities: wind $W$, solar $S$, battery power $P_b$ and energy $E_b$, electrolyser $P_e$, fuel cell $P_f$, hydrogen storage $E_h$, gas $G$, peak grid import $I^{max}$, accredited-capacity deficit $C_{def}$. Hourly: battery $ch_t, dis_t, soc_t$; hydrogen $el_t, fc_t, h2_t$; gas output $g_t$; grid imports to the load $imp_t$ and to the battery $chg_t$; exports $exp_t$.

**Objective** — annualized cost:

$$\min \sum_k (a_k + FOM_k)\,Cap_k + \sum_t\big[v_G g_t + (p_t^+ + a)\,imp_t + (p_t + a)\,chg_t - \sigma p_t\,exp_t\big] + 12\,d\,I^{max} + p_{cap}C_{def}$$

with $a_k$ the annualized capital cost (Section 6), $v_G$ = heat rate × gas price + VOM, $\sigma$ the export share of the wholesale price.

**Hourly constraints**

* Balance: $D_t + ch_t + el_t + exp_t \le W cf^W_t + S cf^S_t + dis_t + fc_t + g_t + imp_t + chg_t$ (surplus is curtailed)
* Battery: $soc_{t+1} = soc_t + \eta\,ch_t - dis_t/\eta$, $\eta=\sqrt{RTE}$; $ch_t,dis_t\le P_b$; $soc_t\le E_b$
* Hydrogen: $h2_{t+1} = h2_t + \eta_{el}el_t - fc_t/\eta_{fc}$; $el_t\le P_e$; $fc_t\le P_f$; $h2_t\le E_h$
* $g_t\le G$; $imp_t\le D_t$; $chg_t\le ch_t$; $exp_t\le W cf^W_t + S cf^S_t$; $imp_t + chg_t\le I^{max}$
* Storage is cyclic (hour 8,760 links to hour 1)
* Off-grid: $imp_t = chg_t = exp_t = 0$

**Annual constraints**

* **24/7 matching** at level $X$: $\sum_t (imp_t + chg_t + g_t) \le (1-X)\sum_t D_t$ — at least a share $X$ of all consumption is met, hour by hour, by the portfolio's own clean output (directly or through storage). Grid charging can be excluded from the count (`charge_counts_as_grid: false`).
* Optional firm capacity: $a_W W + a_S S + a_B B_{acc} + a_{FC}P_f + a_G G + C_{def} \ge F$, with $B_{acc}\le P_b$, $B_{acc}\le E_b/h$.
* Optional annual matching: $W\sum cf^W + S\sum cf^S \ge \sum_t chg_t + \sum_t(D_t - imp_t)$.
* Optional fixed capacities (evaluate a given design).

## 6. Financial and emissions evaluation (`cleanfirm/finance.py`)

* Capital recovery factor $CRF = r(1+r)^N/((1+r)^N-1)$; annualized capital $a = CRF\,[c(1-ITC) + \sum_y 0.6\,c(1-ITC)(1+r)^{-y}]$ with replacements at the end of each equipment life within the horizon.
* Cost of supply = annual cost / energy consumed ($/MWh). Premium = portfolio / reference − 1. NPV of savings = (reference − portfolio annual cost) / CRF. ROI = NPV / net capex. Simple payback = extra net capex / annual operating savings.
* 24/7 clean share $=1-\sum(imp+chg+g)/\sum D$; annual renewable share $= \sum(W cf^W + S cf^S)/\sum D$.
* CO₂ = gas output × $e_{gas}$ + all grid imports × $e_{grid}$ (operational emissions only).

## 7. Uncertainty

* **Cost cases** low / base / high (all parameters together, `costs.low` / `costs.high`).
* **Matching levels**: the full list of each portfolio at base costs; central level for the other analyses.
* **Load levels**: alternative load profiles (`asset.load.levels`).
* **Weather years**: `data.robustness_years`, optionally at a coarser step (`analysis.robustness_step`).
* **Tornado**: one parameter at a time at its low and high value; change in (portfolio − reference) annual cost.
* **Time step**: hours can be averaged into 2- or 3-hour steps (`fast.py`) for exploration; report 1-hour results.

## 8. Inputs: weather, prices, synthetic data

* Real sites: NREL NSRDB solar (pvlib, single-axis tracking) and NREL hourly wind (hub-height interpolation, density correction, power curve), hourly market prices (`cleanfirm/profiles.py`, [data_sources.md](data_sources.md)).
* Synthetic sites (`cleanfirm/synthetic.py`): seeded generators for solar (sun position × multi-day cloudiness), wind (seasonal and diurnal cycles × persistent synoptic variability, calibrated to a target capacity factor) and prices (seasonal and evening peaks, depressed by renewable output, scarcity spikes, negative prices). Realistic in structure, describing no real place.

## 9. Limitations

One weather year per optimization (robustness via other years), perfect foresight, price-taking imports and exports, generic interconnection costs only, operational emissions only, linear costs (no economies of scale: cost per MWh does not change with load size). See [model_notes.md](model_notes.md).
