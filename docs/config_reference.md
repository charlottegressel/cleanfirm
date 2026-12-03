# Configuration reference

A project is a folder with a `config.yaml`; relative paths are resolved against it. The demo ([`projects/demo_datacenter/config.yaml`](../projects/demo_datacenter/config.yaml)) and the template ([`projects/_template/config.yaml`](../projects/_template/config.yaml)) use every section.

## `name`, `description`
Free text shown in the console and outputs.

## `asset`
| Key | Meaning |
|---|---|
| `type` | Free label (`data_center`, `industrial`, `electrolyser`, `campus`, `peaker`, …). |
| `energy_carrier` | What the asset consumes today (`electricity`, `natural gas`, …); documentation only. |
| `load` | Load profile, see below. |
| `firm_capacity` | `none` (default), `peak` (peak × gas accreditation) or a number of accredited MW required from portfolios with `firm: true`. |
| `backup` | Optional `{fraction, life}`: backup generators sized to `fraction` × peak, costed with `backup_capex`, `backup_fom`. |

### `asset.load`
| `type` | Keys |
|---|---|
| `flat` | `mw`, `diurnal_amplitude`, `diurnal_peak_hour`, `seasonal_amplitude`, `seasonal_peak_month` |
| `shape` | `mw`, `monthly` (12 factors), `hourly` (24 factors), `weekend_factor` |
| `windows` | `mw`, `seasons` `{season: [months]}`, `windows` `{season: [[first_hour, last_hour, priority]]}`, `hours` `{season: n}` or `levels` (see below), `resource_weight`, `resource_mix` |
| `csv` | `file`, `column` (default `mw`); 8,760 rows. Without `file`, the column is read from each weather-year profile CSV (load varying with weather) |

`levels` (optional) defines alternative profiles for sensitivity. For `flat`/`shape`/`csv`: `{name: {overrides}}`, e.g. `{peaky: {diurnal_amplitude: 0.15}}` or `{half: {scale: 0.5}}`. For `windows`: named hour sets, each `hours: {...}`, `interpolate: {energy_mwh, from, to}` or `scale: {from, total_hours}`.

## `reference`
| Key | Meaning |
|---|---|
| `type` | `grid`, `grid_backup`, `onsite_gas` or `custom` |
| `label` | Display name |
| `reserve_margin` | `onsite_gas`: installed capacity = peak × (1 + margin), default 0.15 |
| `capacity_mw` | `onsite_gas`: fixed installed capacity (overrides `reserve_margin`) |
| `life` | Equipment life for `onsite_gas` / `custom` (years) |

## `portfolios`
`{name: {...}}`:

| Key | Default | Meaning |
|---|---|---|
| `label`, `short_label`, `color` | | Display |
| `techs` | | Any of `wind`, `solar`, `battery`, `hydrogen`, `gas` |
| `grid` | `connected` | `connected` or `off_grid` |
| `export` | true | Sell surplus renewable output (grid-connected only) |
| `grid_charge` | false | Allow grid energy into the battery |
| `charge_counts_as_grid` | true | Grid charging counts against 24/7 matching |
| `charge_off_duty_only` | false | Grid charging only in hours with zero load (duty-type assets) |
| `matching` | | List of 24/7 matching levels to test (0–1) |
| `central` | middle value | Level used for cost cases, load levels, weather years, tornado |
| `annual_match` | false | Renewable output ≥ grid charging + clean energy consumed over the year |
| `firm` | false | Apply `asset.firm_capacity` |
| `keep_backup` | true if `asset.backup` | Include backup generator cost |
| `fixed_capacities` | | `{Wcap, Scap, Pb, Eb, Pe, Pf, Eh, G: value}` to evaluate a given design |
| `cost_cases`, `levels` | analysis values | Restrict runs for this portfolio |

## `data`
| Key | Meaning |
|---|---|
| `base_year` | Weather year label used for main results |
| `robustness_years` | Other years for `python -m cleanfirm years` |
| `profiles` | `{year: path}` to hourly CSVs (`solar, wind, lmp, month, hour, day`, 8,760 rows) |
| `synthetic` | `seed`, `latitude`, `wind_cf`, `solar_cf`, `mean_price`, `year_to_year: {year: {column: factor}}` for `make-synthetic` |
| `build` | Real-data instructions for `build-profiles`: `utc_offset_hours`; `solar` (`files`, `latitude`, `longitude`, `altitude`, `max_angle`, `gcr`, `dc_ac_ratio`, `dc_losses`, `inverter_eff`, `temp_coeff`); `wind` (`files`, `heights`, `hub_height`, `density_correction`, `losses`, `power_curve`); `prices` (`file`, `timestamp_col`, `price_col`, `available_col`, `dollar_factor`, `fallback_month_hour`) |

## `finance`
`discount_rate` (real), `horizon_years`, `replacement_cost_fraction`.

## `costs`
`base` overrides the defaults below; `low` and `high` override any subset of `base`. Defaults: [assumptions_library.md](assumptions_library.md).

| Key | Unit | Key | Unit |
|---|---|---|---|
| `wind_capex`, `solar_capex` | $/kW | `wind_fom`, `solar_fom` | $/kW-yr |
| `bat_p` / `bat_e` | $/kW / $/kWh | `bat_fom_frac`, `bat_rte`, `bat_itc` | 0–1 |
| `bat_life`, `ely_life`, `fc_life` | years | `ely_capex`, `fc_capex` | $/kW |
| `ely_eff`, `fc_eff`, `h2_itc`, `h2_fom_frac` | 0–1 | `h2s_capex` | $/kWh-H₂ |
| `gas_capex` | $/kW | `gas_fom` | $/kW-yr |
| `gas_vom` | $/MWh | `heat_rate` | MMBtu/MWh |
| `gas_price` | $/MMBtu | `carbon_price` | $/t CO₂ |
| `backup_capex` | $/kW | `backup_fom` | $/kW-yr |
| `custom_capex` | $/kW of peak | `custom_fom` | $/kW-yr |
| `custom_var` | $/MWh | `lmp_mult` | × hourly price |
| `import_adder` | $/MWh | `demand_charge` | $/kW-month |
| `export_share` | share of price | `cap_price` | $/kW-yr |

## `accreditation`
Share of nameplate counted as firm (used only with `firm: true`): `wind`, `solar`, `battery`, `fuel_cell`, `gas`, `storage_hours`.

## `emissions`
`grid_t_per_mwh`, `gas_t_per_mwh`, `custom_t_per_mwh`, `gas_t_per_mmbtu` (carbon price only).

## `analysis`
| Key | Meaning |
|---|---|
| `cost_cases` | Usually `[low, base, high]` |
| `levels` | Load levels to run (`base` + names in `asset.load.levels`) |
| `robustness_step` | Time step for weather-year runs (default 1) |
| `tornado.portfolios` | Portfolios analysed one-at-a-time |
| `tornado.parameters` | `{key, label, keys (moved together), reference_only (affects only the reference)}` |

## `charts`, `outputs`
`charts.dispatch_portfolio`, `charts.dispatch_weeks: [[month, day], ...]`; `outputs.results`, `outputs.figures`.
