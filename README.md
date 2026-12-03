# cleanfirm

**A project-development toolkit to answer one question: can this asset run on its own renewables and storage — and what does it cost compared with how it would be supplied otherwise?**

You describe an energy-consuming **asset** (a data center, a factory, an electrolyser, a campus, or the duty hours of a peaking plant), how it would be **supplied today** (grid, grid + backup generators, on-site gas, or any other source), and the **renewable portfolios** you want to test. For every portfolio, `cleanfirm` optimizes wind, solar, batteries, hydrogen and optional gas firming hour by hour over a full year, at increasing **24/7 clean-energy matching** targets, and reports investment, cost of supply, premium or saving versus the reference, NPV, emissions and grid flows.

![cleanfirm console – results](docs/images/console_results.png)

It contains:

* a **model** — an hourly (8,760 h) capacity-expansion linear program with financial and emissions accounting, driven by one `config.yaml` per project ([`cleanfirm/`](cleanfirm));
* a **console** — an interactive web app to set the load, reference, portfolios and costs and read the results ([`app/`](app));
* a **fictional demo project** — a 300 MW data center with fully synthetic data, used throughout this README ([`projects/demo_datacenter`](projects/demo_datacenter));
* **documentation** of the method, the assumptions and every output ([`docs/`](docs)).

> All numbers below come from the **fictional** demo project with synthetic weather and prices. They show what the toolkit produces; they are not findings about any real site or company.

---

## How it works

```
 1 ASSET                    2 REFERENCE                3 PORTFOLIOS                      4 RESULTS
 ───────                    ───────────                ────────────                      ─────────
 type, energy carrier       how it is supplied         wind · solar · battery ·          investment, $/MWh,
 hourly load (MW):          without the portfolio:     hydrogen · gas firming            premium vs reference,
  · constant ± swings        · grid                    grid-connected or off-grid        NPV, payback,
  · monthly × hourly shape   · grid + backup           24/7 matching targets             24/7 & annual clean share,
  · operating windows        · on-site gas             (e.g. 60 → 100 %)                 CO2, imports, exports,
  · uploaded CSV             · user-defined            → least-cost LP, every hour        curtailment, sensitivities
 firm capacity (optional)
```

1. **Asset.** The hourly electricity demand of the asset over a year. Four ways to build it: a constant load with daily and seasonal swings (data centers, electrolysers), a monthly × hourly shape with weekend factor (factories, campuses), operating hours placed in time-of-day windows (peaking duty, seasonal assets), or any 8,760-hour CSV. Optionally, a firm-capacity requirement and on-site backup generators.
2. **Reference supply.** What the asset would do otherwise: buy from the grid (hourly wholesale price, grid adders, demand charge), the grid plus backup generators, dedicated on-site gas generation, or a user-defined source ($/kW, $/kW-yr, $/MWh, t CO₂/MWh). Computed directly from the hourly load.
3. **Portfolios.** Combinations of wind, solar, batteries, hydrogen (electrolyser + storage + fuel cell) and optional gas firming, either grid-connected (imports and exports allowed) or off-grid. Each is optimized at a list of **24/7 matching** levels: the share of every MWh consumed that the portfolio supplies from its own clean resources, hour by hour (grid energy and gas output count against it).
4. **Results.** For each portfolio and matching level: capacities, investment (before/after storage tax credit), annual cost and cost per MWh, premium and NPV versus the reference, payback, 24/7 and annual clean shares, CO₂, grid imports, exports and curtailment — plus low/base/high cost cases, load-profile and weather-year sensitivities and a tornado chart.

Method and equations: [docs/methodology.md](docs/methodology.md) · design choices: [docs/model_notes.md](docs/model_notes.md).

## Demo project (fictional)

*Lakeshore Compute Campus*: a 300 MW data center (2.6 TWh/yr, ±4 % daily and ±5 % seasonal swing), today supplied by the grid ($30/MWh average wholesale price + $25/MWh grid adders + $8/kW-month demand charge) with 100 % backup generators, in a synthetic market with 40 % wind and 23 % solar capacity factors.

| Option (24/7 matching) | Cost of supply $/MWh | Annual cost $M (low–high) | vs reference | Investment | CO₂ kt/yr |
|---|---|---|---|---|---|
| **Reference**: grid + backup | 77 | 203 (149–285) | — | $0.29 B | 1,051 |
| P1 grid-tied wind + solar + battery, 60 % | 78 | 206 | +1 % | $1.19 B | 421 (−60 %) |
| P1 grid-tied wind + solar + battery, 80 % | 85 | 225 (184–276) | +11 % | $1.80 B | 210 (−80 %) |
| P1 grid-tied wind + solar + battery, 95 % | 104 | 274 | +35 % | $2.89 B | 53 (−95 %) |
| P2 grid-tied + hydrogen, 99 % | 117 | 307 | +51 % | $3.43 B | 11 (−99 %) |
| P3 off-grid wind + solar + battery + hydrogen, 100 % | 134 | 352 (272–494) | +73 % | $3.82 B | 0 (−100 %) |
| P4 off-grid renewables + gas firming, 90 % | 102 | 268 (227–326) | +32 % | $2.65 B | 126 (−88 %) |

| | |
|---|---|
| ![annual cost](projects/demo_datacenter/figures/fig_annual_cost.png) | ![matching](projects/demo_datacenter/figures/fig_matching.png) |
| *Annual cost of supply by component; bars show low/high cost cases.* | *Cost per MWh rises slowly to ~80 % 24/7 matching, then steeply.* |
| ![cost vs CO2](projects/demo_datacenter/figures/fig_cost_co2.png) | ![tornado](projects/demo_datacenter/figures/fig_tornado.png) |
| *Cost–emissions trade-off of every option.* | *What moves the premium of P1 (80 %) and P4 (90 %) the most.* |

![hourly operation](projects/demo_datacenter/figures/fig_dispatch_weeks.png)
*P1 at 80 % matching in a summer and a winter week: wind and solar serve the load, batteries shift energy into the evening and night, the grid fills the gaps and absorbs surplus.*

What the demo shows:

* **The first 60–70 % is nearly free.** Grid-tied wind and solar supply 60 % of every hour's demand for a 1 % premium, cutting CO₂ by 60 %.
* **The last 10–20 % is expensive.** From 80 % to 95 % matching the cost of supply rises from $85 to $104/MWh, and full off-grid operation costs $134/MWh (+73 %) because multi-day low-wind periods need large storage, including 39 GWh of hydrogen.
* **Gas firming is a middle path** for an off-grid site (90 % clean for +32 %), but grid-tied portfolios reach the same matching for less.
* **Market conditions decide the sign.** With high grid prices and adders (high cost case), the 80 % portfolio becomes cheaper than the grid; wholesale prices, grid adders and wind capex matter most.
* **Robust to weather and load shape.** Across three synthetic weather years and steady vs. peaky load profiles, costs move by a few dollars per MWh and the ranking does not change.

Complete outputs: [`projects/demo_datacenter/`](projects/demo_datacenter).

## The console

```bash
streamlit run app/streamlit_app.py        # or: python app/streamlit_app.py   ·   Windows: run_app.bat
```

A dark operator-console interface organised as a workflow — **01 Asset → 02 Reference → 03 Portfolios → 04 Costs → 05 Results**: choose the asset type and its energy carrier, build or upload the load, pick the reference supply, add/edit/remove portfolios and their 24/7 targets, edit every cost, and run at 1-, 2- or 3-hour resolution. Results: indicator table, cost breakdown, investment and CO₂, cost-versus-matching and cost-versus-emissions curves, hourly trace for any week, CSV/Excel export. Guide and free deployment: [docs/app.md](docs/app.md).

| Describe the asset and its hourly load | Build and edit the portfolios |
|---|---|
| ![asset tab](docs/images/console_asset.png) | ![portfolios tab](docs/images/console_portfolios.png) |
| **Compare cost, matching and CO₂ against the reference** | **Inspect hourly operation for any week** |
| ![results tab](docs/images/console_results_curves.png) | ![dispatch](docs/images/console_dispatch.png) |

## Quick start

```bash
git clone https://github.com/<account>/cleanfirm.git && cd cleanfirm
pip install -r requirements.txt

python -m cleanfirm make-synthetic projects/demo_datacenter   # (re)create synthetic site data
python -m cleanfirm all            projects/demo_datacenter   # matrix, weather years, tornado, figures
pytest -q                                                     # regression tests
```

Commands: `make-synthetic`, `build-profiles` (real NREL and market data), `run`, `years`, `tornado`, `charts`, `all`; `--only P1 P3` restricts portfolios, `--step 2` solves at 2-hour resolution. Runs are resumable.

From Python:

```python
from cleanfirm import load_config
from cleanfirm.runner import run_one, run_reference

cfg = load_config("projects/demo_datacenter")
ref = run_reference(cfg, 1)
row, solution, _ = run_one(cfg, 1, "P1", matching=0.9)
print(f"reference {ref['cost_per_mwh']:.0f} $/MWh  ->  P1 at 90 %: {row['cost_per_mwh']:.0f} $/MWh, "
      f"{row['co2_t'] / ref['co2_t'] - 1:+.0%} CO2")
```

## Your own project

Copy [`projects/_template`](projects/_template), describe the asset and its load, choose the reference supply, list the portfolios, then either start with synthetic site data (`make-synthetic`) or point the project to hourly NREL weather and market prices for the site (`build-profiles`). Step by step: [docs/new_project.md](docs/new_project.md) · every key: [docs/config_reference.md](docs/config_reference.md) · data: [docs/data_sources.md](docs/data_sources.md).

Typical uses: siting and sizing a renewable supply for a data center; testing a 24/7 clean-energy procurement target; screening an off-grid industrial site; comparing a proposed gas plant (as `onsite_gas` reference with a `windows` load) with storage-based alternatives.

## Repository map

```
cleanfirm/            model package
  config.py           load / validate a project config, defaults
  load.py             asset load profile (flat, shape, windows, csv)
  reference.py        reference supply (grid, grid + backup, on-site gas, custom)
  optimize.py         linear program (SciPy / HiGHS)
  finance.py          annualization and indicators
  runner.py           reference + portfolio matrix, weather years, tornado (resumable)
  synthetic.py        synthetic site generator (weather + prices)
  profiles.py         hourly inputs from NREL and market data
  fast.py             coarse time-step mode
  duty.py             helpers for operating-window profiles
  charts.py, cli.py   report figures, command line
app/                  console: streamlit_app.py, engine.py, style.py
projects/
  _template/          starting point for a new project
  demo_datacenter/    fictional demo: config, synthetic data, results, figures
docs/                 methodology, model notes, assumptions, configuration, guides
tests/                regression tests on the demo project
```

## Documentation

| Document | Content |
|---|---|
| [methodology.md](docs/methodology.md) | Method, formulation and equations |
| [model_notes.md](docs/model_notes.md) | Design choices, validation, limitations |
| [assumptions_library.md](docs/assumptions_library.md) | Default costs and performance values with public sources |
| [config_reference.md](docs/config_reference.md) | Every configuration key |
| [new_project.md](docs/new_project.md) | Building a new project step by step |
| [data_sources.md](docs/data_sources.md) | Where to download weather and price data |
| [outputs.md](docs/outputs.md) | Every result column, KPI and figure |
| [app.md](docs/app.md) | Using and publishing the console |

## Citation and licence

If you use `cleanfirm`, please cite it (see [`CITATION.cff`](CITATION.cff)). Released under the [MIT licence](LICENSE). Contributions welcome — see [CONTRIBUTING.md](CONTRIBUTING.md).
