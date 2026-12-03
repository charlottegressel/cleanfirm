# Data sources

No data at hand? `python -m cleanfirm make-synthetic <case>` generates synthetic inputs (see the `data.synthetic` block of the demo config) so the whole workflow can be tested first.

Raw data files are **not** stored in the repository (size and redistribution terms). Each project keeps them locally in `data/raw/` and stores the processed hourly profiles in `data/processed/`, which are versioned.

## Solar — NREL National Solar Radiation Database (NSRDB)

* Portal: https://nsrdb.nrel.gov/ (or the NREL Developer API, free key: https://developer.nrel.gov/)
* Dataset: PSM v3/v4 (USA & Americas), the year(s) of interest, 30- or 60-minute resolution, UTC.
* Fields needed: `GHI, DNI, DHI, Temperature, Wind Speed`.
* Format expected by `cleanfirm`: the standard NSRDB CSV with two metadata rows followed by a header row `Year, Month, Day, Hour, Minute, ...`.

## Wind — NREL hourly wind resource data

* NREL WIND Toolkit / WTK-LED via the NREL Developer API or the Wind Prospector.
* Fields needed: wind speed at two heights bracketing the hub height (e.g. 100 m and 120 m), air temperature and pressure at the lower height.
* Format expected: one metadata row, then a header row with `Year, Month, Day, Hour, Minute, wind speed at 100m (m/s), wind speed at 120m (m/s), air temperature at 100m (C), air pressure at 100m (hPa)` (heights are configurable).

## Wholesale electricity prices

* **MISO**: market reports, real-time or day-ahead LMPs by load zone/hub — https://www.misoenergy.org/markets-and-operations/real-time--market-data/market-reports/.
* **PJM**: Data Miner 2, "Real-Time Hourly LMPs" or "Day-Ahead Hourly LMPs" by zone — https://dataminer2.pjm.com/
* Format expected: a CSV with a UTC timestamp column and a price column (names set in `data.build.prices`), optionally an availability flag column. Prices should be converted to the model's dollar year (`dollar_factor`).

## Other references used for assumptions

* Technology costs: NREL Annual Technology Baseline (https://atb.nrel.gov/), Lazard LCOE+ (annual).
* Natural gas prices: EIA Short-Term Energy Outlook and monthly state prices.
* Grid emission rates: EIA State Electricity Profiles (https://www.eia.gov/electricity/state/).
* Capacity prices: grid operator auction results (MISO PRA, PJM BRA).
* Federal tax credits: Public Law 119-21 (2025), 26 U.S.C. §§45Y and 48E, IRS Notice 2025-42.
