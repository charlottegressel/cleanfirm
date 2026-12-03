# Assumptions library

Default values (`cleanfirm/config.py: DEFAULT_COSTS`) used by the demo project and the template, with the public sources they come from. They are generic US ranges for projects coming online around 2030, in real 2026 dollars. **Every real study should re-check them** against the latest editions of the sources and against regional conditions, and record its own values in an `ASSUMPTIONS.md` next to its config.

"Low" is the value most favourable to the technology concerned; "high" the least favourable. In the cost cases, all parameters move together.

## Grid supply

| Parameter | Low | Base | High | Unit | Basis |
|---|---|---|---|---|---|
| Wholesale price | × 0.8 | hourly LMP | × 1.5 | $/MWh | ISO hourly LMPs for the load zone [12] |
| Grid adders (T&D, retail) | 15 | 25 | 35 | $/MWh | Utility large-customer tariffs; check the local tariff |
| Demand charge | 5 | 8 | 12 | $/kW-month | Utility large-customer tariffs |
| Export value | — | 85 % | — | of wholesale price | Merchant sale / PPA discount |
| Grid CO₂ | — | regional average | — | t/MWh | EIA State Electricity Profiles [8] |

## Backup generators

| Parameter | Low | Base | High | Unit | Basis |
|---|---|---|---|---|---|
| Capital cost | 700 | 900 | 1,200 | $/kW | Diesel / gas gensets for critical facilities (indicative) |
| Fixed O&M | — | 10 | — | $/kW-yr | Testing and maintenance (indicative) |

## Gas generation (reference `onsite_gas` or portfolio firming)

The demo uses reciprocating engines / aeroderivatives for firming ($1,300/kW, 9.0 MMBtu/MWh); the values below are for a simple-cycle combustion turbine.

| Parameter | Low | Base | High | Unit | Basis |
|---|---|---|---|---|---|
| Capital cost | 1,500 | 1,800 | 2,600 | $/kW | NREL ATB simple-cycle CT; high reflects 2025–26 turbine price escalation reported by EPRI and GridLab [1][5][6] |
| Fixed O&M | — | 30 | — | $/kW-yr | NREL ATB (~$22) + firm gas transport allowance [1] |
| Variable O&M | — | 6 | — | $/MWh | NREL ATB / EIA AEO [1][7] |
| Heat rate | 9.6 | 10.2 | 11.0 | MMBtu/MWh | F-class simple cycle [1] |
| Delivered gas price, 30-yr levelized | 3.00 | 4.50 | 7.00 | $/MMBtu | EIA STEO / AEO Henry Hub + delivery + real escalation [7] |
| CO₂ rate | — | 0.55–0.62 | — | t/MWh | 0.0531 t/MMBtu × heat rate; higher if calibrated to an air permit [8] |
| Firm-capacity credit | — | 85 % | — | | Typical class-average accreditation of CTs [9] |

## Wind and solar

| Parameter | Low | Base | High | Unit | Basis |
|---|---|---|---|---|---|
| Wind capital cost | 1,400 | 1,700 | 2,100 | $/kW | NREL ATB land-based wind, Lazard LCOE+, incl. $100–150/kW interconnection [1][2] |
| Wind fixed O&M | — | 42 | — | $/kW-yr | NREL ATB [1] |
| Solar capital cost | 1,100 | 1,400 | 1,700 | $/kWac | NREL ATB single-axis tracking PV, Lazard [1][2] |
| Solar fixed O&M | — | 22 | — | $/kWac-yr | NREL ATB [1] |
| Firm-capacity credit | — | wind 15 %, solar 10 % | — | | Winter-season class values, the binding season for these resources [9] |
| Tax credits | — | none | — | | US: P.L. 119-21 ends §45Y/§48E credits for wind and solar placed in service after 2027 unless construction began by 4 July 2026 [10][11] |

## Batteries (lithium-ion, LFP)

| Parameter | Low | Base | High | Unit | Basis |
|---|---|---|---|---|---|
| Power-related cost | 200 | 300 | 350 | $/kW | Lazard LCOS / NREL battery projections [2][3] |
| Energy-related cost | 140 | 200 | 260 | $/kWh | 4-h system ≈ $275/kWh, within the $230–320/kWh turnkey range [2][3] |
| Fixed O&M | — | 2.5 % | — | of capex / yr | NREL ATB [1] |
| Round-trip efficiency | — | 86 % | — | | Typical utility LFP |
| Life | — | 15 yr, replaced at 60 % of cost | — | | NREL battery cost projections [3] |
| Investment tax credit | 30 % | 30 % | 0 % | | US §48E energy-storage credit (unchanged by P.L. 119-21 through 2033) [10] |
| Firm-capacity credit | — | 90 %, up to 4-h equivalent | — | | Typical storage accreditation [9] |

## Hydrogen (electrolyzer, storage, fuel cell)

| Parameter | Low | Base | High | Unit | Basis |
|---|---|---|---|---|---|
| Electrolyzer | 1,200 | 1,800 | 2,500 | $/kW | DOE Hydrogen Program, Lazard LCOH (indicative) [4][2] |
| Electrolyzer efficiency | — | 70 % | — | LHV | |
| Fuel cell | 1,000 | 1,500 | 2,500 | $/kW | Stationary fuel cell (indicative) [4] |
| Fuel-cell efficiency | — | 55 % | — | LHV | Round trip ≈ 38.5 % |
| Hydrogen storage | 5 | 12 | 25 | $/kWh-H₂ | Geologic (low) to pressure vessels (high) [4] |
| Fixed O&M | — | 3 % (ely, FC), 1 % (storage) | — | of capex / yr | Rule of thumb |
| Investment tax credit | 30 % | 30 % | 0 % | | Treated as energy storage |

## Capacity market, finance

| Parameter | Low | Base | High | Unit | Basis |
|---|---|---|---|---|---|
| Capacity price (deficit) | 50 | 100 | 160 | $/kW-yr | Capacity auction results; cost of new entry of a CT [9] |
| Discount rate | — | 6 % | — | real | Regulated-utility cost of capital (~8 % nominal − ~2 % inflation) |
| Horizon | — | 25–30 | — | years | Typical contract / asset life |

## Sources

1. NREL, *Annual Technology Baseline*. https://atb.nrel.gov/
2. Lazard, *Levelized Cost of Energy+* (LCOE, LCOS, LCOH), latest edition.
3. NREL, *Cost Projections for Utility-Scale Battery Storage* (annual update). https://docs.nrel.gov/docs/fy25osti/93281.pdf
4. US DOE Hydrogen and Fuel Cell Technologies Office, program records and targets.
5. GridLab, *The New Reality of Power Generation: Increasing Gas Turbine Costs* (2025).
6. EPRI and trade press (Power Engineering, Utility Dive) on 2025–26 gas turbine prices and lead times.
7. US EIA, *Short-Term Energy Outlook* and *Annual Energy Outlook*.
8. US EPA emission factors; US EIA *State Electricity Profiles*. https://www.eia.gov/electricity/state/
9. Grid-operator capacity accreditation and auction documents (e.g. MISO PRA, PJM BRA / ELCC).
10. Public Law 119-21 (4 July 2025), §§70512–70513; 26 U.S.C. §§45Y, 48E.
11. IRS Notice 2025-42, beginning-of-construction rules for §§45Y and 48E.
12. MISO, PJM and other ISO market data portals (see [data_sources.md](data_sources.md)).
