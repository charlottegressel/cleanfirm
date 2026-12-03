# Building a new project

## 1. Create the folder

```bash
cp -r projects/_template projects/<my_project>
```
Edit `projects/<my_project>/config.yaml`: every `TODO` must be checked. All keys: [config_reference.md](config_reference.md).

## 2. Describe the asset

* `asset.type` and `asset.energy_carrier` — what it is and what it consumes today.
* `asset.load` — pick the profile type:

| Asset | Load type | Typical inputs |
|---|---|---|
| Data center, electrolyser, continuous process | `flat` | average MW, daily and seasonal swing |
| Factory, campus, commercial building | `shape` | base MW, 12 monthly and 24 hourly factors, weekend factor |
| Peaking duty, seasonal or shift asset | `windows` | MW while running, hours per season, time windows |
| Measured or simulated profile | `csv` | 8,760 hourly MW values |

* An asset that burns fuel today (boilers, furnaces) is modeled through the electric load it would have once electrified (e.g. heat demand ÷ heat-pump COP).
* `asset.firm_capacity` — only if the portfolio must also provide accredited capacity (e.g. comparison with a firm plant).
* `asset.backup` — backup generators kept in all cases (typical for data centers).

## 3. Choose the reference supply

| `reference.type` | When | Key inputs |
|---|---|---|
| `grid` | the asset would buy from the grid | `lmp_mult`, `import_adder`, `demand_charge`, `emissions.grid_t_per_mwh` |
| `grid_backup` | grid + backup generators | as above + `backup_capex`, `backup_fom`, `asset.backup` |
| `onsite_gas` | dedicated gas engines / turbines | `gas_capex`, `gas_fom`, `gas_vom`, `heat_rate`, `gas_price`, `emissions.gas_t_per_mwh`, `reserve_margin` |
| `custom` | any other source or contract | `custom_capex`, `custom_fom`, `custom_var`, `emissions.custom_t_per_mwh` |

## 4. Define the portfolios

Each portfolio is a set of technologies, a grid mode and a list of 24/7 matching levels:

```yaml
portfolios:
  P1: {label: "Wind + solar + battery", techs: [wind, solar, battery], grid: connected,
       matching: [0.6, 0.8, 0.9, 0.95], central: 0.8}
  P2: {label: "Off-grid with hydrogen", techs: [wind, solar, battery, hydrogen], grid: off_grid, matching: [1.0]}
  P3: {label: "Off-grid with gas firming", techs: [wind, solar, battery, gas], grid: off_grid, matching: [0.85, 0.95]}
```

## 5. Site data

* **Start without data:** keep `data.synthetic` and run `python -m cleanfirm make-synthetic projects/<my_project>` (set latitude, target capacity factors and mean price).
* **Real site:** download NREL NSRDB solar, NREL hourly wind and hourly market prices ([data_sources.md](data_sources.md)) into `data/raw/`, describe them in `data.build` (UTC offset, coordinates, hub height, price columns) and run `python -m cleanfirm build-profiles projects/<my_project>`. Check the printed capacity factors.

## 6. Costs and market

Only values that differ from the defaults in [assumptions_library.md](assumptions_library.md) need to be written. Check in particular grid adders and demand charges (local tariff), export value, gas price, tax credits and emission factors. Record every value and its source in an `ASSUMPTIONS.md` next to the config.

## 7. Run

```bash
python -m cleanfirm run     projects/<my_project>          # add --step 2 for a fast first pass
python -m cleanfirm years   projects/<my_project>
python -m cleanfirm tornado projects/<my_project>
python -m cleanfirm charts  projects/<my_project>
```

Or open the console (`streamlit run app/streamlit_app.py`), select the project and adjust everything interactively. Results: `results/` ([outputs.md](outputs.md)); figures: `figures/`.

## 8. Keep confidential projects private

Projects with confidential inputs should live outside the repository, or in a folder ending in `_private` (ignored by Git). Never commit raw third-party data (`data/raw/` is ignored).
