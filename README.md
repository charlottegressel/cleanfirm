# *Cleanfirm* - Least-Cost Renewable Portfolio Design for Large Loads

***A project-development toolkit for the techno-economic evaluation of renewable and storage portfolios serving large loads***

`cleanfirm` determines the least-cost configuration of wind, solar, battery storage, hydrogen storage and optional gas firming required to supply a large electrical load at a specified level of hourly (24/7) clean-energy matching, and compares it with a reference supply option. The load may represent a data center, an industrial facility, an electrolyser, a campus, or the dispatch obligation of a peaking plant. Reference options include grid supply, grid supply with backup generation, dedicated on-site gas generation, or a user-defined source. Each portfolio is optimized over a full year at hourly resolution (8,760 h) for a range of matching targets; reported metrics include capital expenditure, annualized cost of supply, levelized cost, cost premium and net present value relative to the reference, CO₂ emissions and grid exchanges.

![cleanfirm console – results](docs/images/console_results.png)

The repository comprises:

* **Model** — an hourly capacity-expansion linear program with financial and emissions accounting, parameterized by one `config.yaml` per project ([`cleanfirm/`](cleanfirm));
* **Console** — an interactive web interface for defining the load, reference, portfolios and cost assumptions and for analysing results ([`app/`](app));
* **Demonstration project** — a fictional 300 MW data center with fully synthetic weather and price data ([`projects/demo_datacenter`](projects/demo_datacenter));
* **Documentation** — formulation, assumptions, configuration and outputs ([`docs/`](docs)).

> All figures reported below are derived from the fictional demonstration project with synthetic inputs. They illustrate model outputs and do not represent findings for any actual site or organization.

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

1. **Asset.** Annual hourly electricity demand, specified as (i) a constant load with diurnal and seasonal variation (data centers, electrolysers), (ii) a monthly × hourly profile with weekend factor (industrial sites, campuses), (iii) operating hours allocated to time-of-day windows (peaking duty, seasonal assets), or (iv) an arbitrary 8,760-hour time series. An accredited firm-capacity requirement and on-site backup generation may be specified.
2. **Reference supply.** The counterfactual supply option: grid purchases (hourly wholesale price, delivery adders, demand charge), grid supply with backup generation, dedicated on-site gas generation, or a user-defined source characterized by capital cost ($/kW), fixed cost ($/kW-yr), variable cost ($/MWh) and emission factor (t CO₂/MWh). Reference costs are computed analytically from the hourly load.
3. **Portfolios.** Combinations of wind, solar, battery storage, hydrogen (electrolyser, storage, fuel cell) and optional gas firming, either grid-connected (imports and exports permitted) or islanded. Each portfolio is optimized for a set of **24/7 matching** targets, defined as the share of annual consumption supplied in the same hour by the portfolio's own clean resources; grid imports and gas generation count against the target.
4. **Results.** For each portfolio and matching target: installed capacities, capital expenditure (gross and net of investment tax credits), annualized and levelized cost of supply, premium and NPV relative to the reference, payback period, hourly and annual clean-energy shares, CO₂ emissions, grid imports, exports and curtailment. Uncertainty is addressed through low/base/high cost cases, alternative load profiles, multiple weather years and one-at-a-time (tornado) sensitivities.

Formulation: [docs/methodology.md](docs/methodology.md) · modelling choices and limitations: [docs/model_notes.md](docs/model_notes.md).

## Demonstration project (fictional)

*Lakeshore Compute Campus*: a 300 MW data center (2.6 TWh/yr; ±4 % diurnal and ±5 % seasonal variation). The reference is grid supply (average wholesale price $30/MWh, delivery adders $25/MWh, demand charge $8/kW-month) with backup generation sized to 100 % of peak load. Synthetic resource data yield capacity factors of 40 % for wind and 23 % for solar.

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
| *Annual cost of supply by component; error bars indicate low/high cost cases.* | *Levelized cost versus 24/7 matching target.* |
| ![cost vs CO2](projects/demo_datacenter/figures/fig_cost_co2.png) | ![tornado](projects/demo_datacenter/figures/fig_tornado.png) |
| *Cost–emissions trade-off across options.* | *One-at-a-time sensitivity of the premium, P1 (80 %) and P4 (90 %).* |

![hourly operation](projects/demo_datacenter/figures/fig_dispatch_weeks.png)
*Hourly dispatch of P1 at 80 % matching, representative summer and winter weeks: wind and solar serve the load, storage shifts energy to evening and night hours, and the grid supplies residual demand and absorbs surplus generation.*

Principal results of the demonstration case:

* **Low-cost range up to ~60–70 % matching.** A grid-connected wind–solar–battery portfolio achieves 60 % hourly matching at a 1 % cost premium, with a 60 % reduction in CO₂ emissions.
* **Rising marginal cost at high matching.** Between 80 % and 95 % matching, the levelized cost increases from $85 to $104/MWh. Islanded operation at 100 % reaches $134/MWh (+73 %), driven by the storage required for multi-day low-wind periods, including 39 GWh of hydrogen storage.
* **Gas firming.** For an islanded site, gas firming achieves 90 % matching at a 32 % premium; grid-connected portfolios reach the same matching at lower cost.
* **Sensitivity to market conditions.** Under the high cost case (higher grid prices and adders), the 80 % portfolio is cheaper than the reference. Wholesale prices, delivery adders and wind capital cost are the dominant parameters.
* **Robustness.** Across three synthetic weather years and two load profiles, levelized costs vary by a few $/MWh and the ranking of options is unchanged.

Complete outputs: [`projects/demo_datacenter/`](projects/demo_datacenter).

## The console

```bash
streamlit run app/streamlit_app.py        # or: python app/streamlit_app.py   ·   Windows: run_app.bat
```

The console follows the modelling workflow — **01 Asset → 02 Reference → 03 Portfolios → 04 Costs → 05 Results**. It supports definition or upload of the load profile, selection of the reference supply, creation and editing of portfolios and their matching targets, modification of all cost parameters, and solution at 1-, 2- or 3-hour resolution. Outputs include the indicator table, cost breakdown, capital expenditure and CO₂, cost–matching and cost–emissions curves, hourly dispatch for any week, and CSV/Excel export. User guide and deployment: [docs/app.md](docs/app.md).

| Asset definition and hourly load | Portfolio configuration |
|---|---|
| ![asset tab](docs/images/console_asset.png) | ![portfolios tab](docs/images/console_portfolios.png) |
| **Cost, matching and CO₂ relative to the reference** | **Hourly dispatch** |
| ![results tab](docs/images/console_results_curves.png) | ![dispatch](docs/images/console_dispatch.png) |

## Quick start

```bash
git clone https://github.com/<account>/cleanfirm.git && cd cleanfirm
pip install -r requirements.txt

python -m cleanfirm make-synthetic projects/demo_datacenter   # (re)create synthetic site data
python -m cleanfirm all            projects/demo_datacenter   # matrix, weather years, tornado, figures
pytest -q                                                     # regression tests
```

Commands: `make-synthetic`, `build-profiles` (NREL resource and market price data), `run`, `years`, `tornado`, `charts`, `all`. Options: `--only P1 P3` restricts the portfolios, `--step 2` solves at 2-hour resolution. Runs are resumable.

Python interface:

```python
from cleanfirm import load_config
from cleanfirm.runner import run_one, run_reference

cfg = load_config("projects/demo_datacenter")
ref = run_reference(cfg, 1)
row, solution, _ = run_one(cfg, 1, "P1", matching=0.9)
print(f"reference {ref['cost_per_mwh']:.0f} $/MWh  ->  P1 at 90 %: {row['cost_per_mwh']:.0f} $/MWh, "
      f"{row['co2_t'] / ref['co2_t'] - 1:+.0%} CO2")
```

## New projects

A project is created from [`projects/_template`](projects/_template) by specifying the asset and its load, the reference supply and the portfolios, with either synthetic site data (`make-synthetic`) or hourly NREL resource data and market prices for the site (`build-profiles`). Procedure: [docs/new_project.md](docs/new_project.md) · configuration keys: [docs/config_reference.md](docs/config_reference.md) · data sources: [docs/data_sources.md](docs/data_sources.md).

Typical applications: siting and sizing of dedicated renewable supply for data centers; evaluation of 24/7 clean-energy procurement targets; screening of islanded industrial sites; comparison of proposed gas generation (an `onsite_gas` reference with a `windows` load) with storage-based alternatives.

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

Please cite `cleanfirm` using the metadata in [`CITATION.cff`](CITATION.cff). Released under the [MIT licence](LICENSE). Contribution guidelines: [CONTRIBUTING.md](CONTRIBUTING.md).
