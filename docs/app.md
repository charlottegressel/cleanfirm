# The cleanfirm console

An interactive front end to the toolkit: describe an asset, its reference supply and the renewable portfolios to test, run the optimization and read the results.

## Start

```bash
pip install -r requirements.txt
streamlit run app/streamlit_app.py
```

`python app/streamlit_app.py` also works (the script relaunches itself with Streamlit, e.g. from an editor's *Run* button). On Windows, double-click `run_app.bat`. The console opens at http://localhost:8501; stop it with Ctrl+C.

### Publish it (free)

1. Push the repository to GitHub.
2. On https://share.streamlit.io choose *Create app*, select the repository and set the main file to `app/streamlit_app.py`.
3. The theme in `.streamlit/config.toml` is applied automatically.

Free hosting has limited CPU: online users should work at 2- or 3-hour steps.

## Workflow

**Sidebar** — project whose `config.yaml` provides the defaults; site data (project weather year, or an uploaded 8,760-row file with `solar, wind, lmp, month, hour, day`); time step (1 h exact, 2 h fast, 3 h quick look).

**01 · Asset**
* asset type and the energy it consumes today;
* load profile: constant ± daily/seasonal swing, monthly × hourly shape (editable factor tables, weekend factor), operating hours in time windows (hours per season, editable windows), or an uploaded CSV (column `mw`);
* firm capacity required from portfolios (none / peak / MW) and backup generators;
* strip with energy, average, peak, load factor and operating hours, plus the load map; export the profile as CSV.

**02 · Reference** — grid, grid + backup, on-site gas (installed margin) or user-defined source; emission factors.

**03 · Portfolios** — include, rename, add or remove portfolios; for each: technologies (wind, solar, battery, hydrogen, gas), grid-connected or off-grid, exports, grid charging and the list of 24/7 matching levels.

**04 · Costs** — editable low/base/high table for grid, backup, gas, user source, wind and solar, battery, hydrogen and market parameters; finance; firm-capacity credits. Optionally run low/high cost cases.

**05 · Results** — after *Run portfolio optimization*:
* strip: reference cost and CO₂, lowest-cost and cleanest options with their premium;
* indicator table (portfolio, investment, operating and annual cost, $/MWh, premium, NPV, payback, 24/7 and annual clean shares, CO₂, imports, exports, curtailment);
* annual cost breakdown, investment and CO₂, cost-versus-matching and cost-versus-emissions curves;
* hourly trace for any portfolio and week;
* export: CSV summary and an Excel workbook (summary, every run, assumptions, hourly trace).

**Notes** — definitions.

Weather-year robustness and tornado sensitivity are run from the command line.

## Code

`app/streamlit_app.py` (interface), `app/engine.py` (computation, no Streamlit dependency), `app/style.py` (visual identity), `.streamlit/config.toml` (theme).
