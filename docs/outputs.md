# Outputs and KPIs

Files are written to `projects/<project>/results/` and `figures/` (configurable in `outputs`).

## `results_<year>.csv` — one row per run

The reference supply appears with `scenario = REF`; each portfolio run has its name and `target` = 24/7 matching level.

| Column | Meaning | Unit |
|---|---|---|
| `scenario`, `label` | `REF` or portfolio name, description | |
| `year`, `level`, `costcase`, `target` | weather year, load level, cost case, matching target | |
| `Wcap, Scap` | wind, solar built | MW |
| `Pb, Eb` | battery power, energy | MW, MWh |
| `Pe, Pf, Eh` | electrolyser, fuel cell, hydrogen storage | MW, MW, MWh |
| `G` | gas generation (portfolio firming, or reference on-site gas) | MW |
| `capex_total`, `capex_net_itc`, `capex_<tech>` | investment before / after storage tax credit | $ |
| `fom` | fixed O&M (incl. backup generators) | $/yr |
| `fuel` | gas fuel + variable O&M (+ carbon price) | $/yr |
| `grid_cost` | grid energy (price + adders), demand charge, capacity deficit | $/yr |
| `sales` | export revenue | $/yr |
| `opex_net` | `fom + fuel + grid_cost − sales` | $/yr |
| `annual_cost` | annualized capital + `opex_net` | $/yr |
| `pv_cost` | present value over the horizon | $ |
| `cost_per_mwh` | `annual_cost / energy_mwh` — cost of supply | $/MWh |
| `energy_mwh`, `peak_mw` | load energy and peak | MWh/yr, MW |
| `hourly_matching` | achieved 24/7 clean share | 0–1 |
| `annual_re_share` | renewable generation / consumption | ratio |
| `co2_t`, `co2_t_per_mwh` | operational CO₂ | t/yr, t/MWh |
| `grid_import_mwh`, `gas_mwh`, `export_mwh`, `curtailment_mwh` | energy flows | MWh/yr |
| `re_generation_mwh` | wind + solar generation | MWh/yr |
| `peak_import_mw`, `cap_deficit_mw` | peak grid import, firm-capacity shortfall | MW |
| `solve_s`, `step` | solver time, time step | s, h |

## `kpis.csv` — summary (base load level, base costs)

One row for the reference and one per portfolio and matching level, with: investment, operating cost, annual cost and its low/high bounds, cost of supply, `premium_pct` (vs reference), `npv_savings_M`, `roi_pct`, `payback_yr`, `cfe_pct` (24/7), `annual_re_pct`, `co2_kt`, `co2_change_pct`, capacities, grid imports, exports, curtailment and the cost breakdown used in the figures. Columns ending in `_M` are $ million.

## Other files

* `results_years.csv` — reference and central portfolios for each robustness weather year.
* `tornado_<portfolio>.csv` — `d_lo`, `d_hi`: (portfolio − reference) annual cost with the parameter at its low / high value; row `base` is the reference point.
* `solutions/*.pkl` — full hourly solutions of base runs (local only, not versioned).

## Figures

| File | Content |
|---|---|
| `fig_load.png` | load profile heat-map |
| `fig_annual_cost.png` | annual cost by component, reference and central portfolios, low/high bars |
| `fig_matching.png` | cost of supply versus 24/7 matching |
| `fig_cost_co2.png` | cost versus CO₂ for every option |
| `fig_portfolio_co2.png` | capacities built and CO₂ |
| `fig_load_level.png` | sensitivity to the load profile |
| `fig_tornado.png` | one-at-a-time sensitivity |
| `fig_dispatch_weeks.png` | hourly operation in selected weeks |
| `fig_years.png` | robustness across weather years |
