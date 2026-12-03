# Model notes: design choices, validation and limitations

Why the model is built the way it is. The formulation is in [methodology.md](methodology.md).

## 1. Framing: asset, reference, portfolios

A renewable supply is only meaningful relative to (i) **what** must be supplied, hour by hour, and (ii) **what it replaces**. The toolkit therefore separates three inputs that are often blurred in project screening:

* the **asset load** — the hours and MW the asset needs, which drive storage needs far more than annual energy;
* the **reference supply** — the cost and emissions of the default option, computed from the same hourly load and prices;
* the **portfolios** — candidate supplies, each optimized for the same load.

Every result is reported both in absolute terms and as a premium or saving versus the reference.

## 2. 24/7 matching rather than annual matching

Annual matching (renewable output ≥ consumption over the year) can be met while the asset runs on fossil-heavy grid power at night or in calm weeks. Hourly matching measures what share of each hour's consumption is actually supplied by the asset's own clean resources. It is the metric used by 24/7 carbon-free energy procurement, and it is what exposes the real cost driver: the last percent of firmness. The model sweeps matching levels (e.g. 60 → 100 %) so that the cost curve, not a single point, informs the decision. Annual matching remains available as an extra constraint.

Gas output and grid energy both count as non-clean. Grid charging of batteries counts as grid energy by default (conservative); `charge_counts_as_grid: false` relaxes this.

## 3. Grid-connected versus off-grid

* **Grid-connected** portfolios import (wholesale price + adders, demand charge on peak import) and export surplus (a share of the wholesale price). The grid provides reliability; no firm-capacity constraint is applied unless requested.
* **Off-grid** portfolios must serve every hour themselves, which is the most demanding case: seasonal storage (hydrogen) or firming generation (gas) is required.
* A **firm-capacity** requirement (`asset.firm_capacity`) reproduces capacity-market or utility planning rules, e.g. when comparing with a firm plant on a like-for-like basis.

## 4. Reference options

The reference is computed analytically: a grid supply has no capacity to size; on-site gas is sized to peak × (1 + margin) and runs for every MWh; a custom source covers contracts or technologies not modeled explicitly. Backup generators, typical for data centers, are kept in the reference and in every portfolio, so their cost does not bias the comparison (set `keep_backup: false` in a portfolio to remove them).

## 5. Load profiles

* `flat` captures 24/7 assets with modest swings; the swings matter for storage sizing.
* `shape` reflects shifts, weekends and seasons.
* `windows` places a fixed number of operating hours in stated windows and, within equal priority, in the hours with the least wind and sun — a conservative choice for assets that run "when needed" (e.g. peaking duty).
* Any measured or simulated profile can be uploaded as CSV.

Because the model is linear, costs scale proportionally with load size: cost per MWh depends on the load's *shape*, not its size. Load-level sensitivities therefore change the shape.

## 6. Costs and finance

Real dollars, one horizon, capital recovery with mid-life replacements. Storage tax credits are explicit (`bat_itc`, `h2_itc`); credits for generation can be represented through lower capex. Exports earn a share of the hourly price (`export_share`) and nothing in negative-price hours.

## 7. Time resolution and speed

About 11 variables and 12 constraints per hour (≈ 100,000 × 110,000 for a year); HiGHS solves a grid-connected portfolio in 15–40 s and an off-grid hydrogen portfolio in about a minute on a laptop. `fast.py` averages consecutive hours into 2- or 3-hour steps with storage equations scaled by the step: on the demo project, 2-hour results are within about 1–3 % of hourly ones.

## 8. Validation

`tests/test_demo.py` checks synthetic-data reproducibility, the load profile, the reference cost, a portfolio's cost and achieved matching, zero grid flows off-grid, fast-mode accuracy and the fixed-design option. Hourly energy balances can be inspected in the console or in `results/solutions/*.pkl`; reference costs can be checked by hand from the formulas in the methodology.

## 9. Limitations

* One weather year per optimization; extreme multi-week events may be under-represented (re-run other years).
* Perfect foresight of weather and prices within the year.
* Price-taker: imports and exports do not change market prices; very large portfolios would.
* No economies of scale, land, permitting, transmission expansion or interconnection queue modeled beyond generic interconnection cost.
* Operational CO₂ only (no life-cycle or upstream methane), average grid emission factor (no marginal emissions).
* Accreditation values are approximations of grid-operator methods.

## 10. Synthetic data

`synthetic.py` generates seeded, calibrated solar, wind and price series reproducing what matters for storage sizing — day/night and seasonal cycles, multi-day calm spells, evening price peaks, prices depressed by renewables, spikes and negative prices — without describing any real place. Use it to learn, teach and test; use real data for decisions.
