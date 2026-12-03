"""Reference supply: how the asset would be powered without a renewable portfolio.

``reference.type``
  grid         all energy bought from the grid (hourly price + adder, demand charge)
  grid_backup  grid supply plus backup generators sized to a share of peak load
  onsite_gas   dedicated gas generation (turbines / engines) sized to peak × (1 + reserve),
               or to a fixed ``capacity_mw``
  custom       any other source: $/kW capex, $/kW-yr fixed cost, $/MWh variable cost,
               t CO2/MWh (e.g. an existing contract, nuclear PPA, diesel)

Costs are computed directly from the hourly load and prices (no optimization
needed) and returned with the same keys as ``finance.kpis`` so that the
reference can be compared row-by-row with the portfolios.
"""
from __future__ import annotations

import numpy as np

from .finance import Finance


def backup_cost(cfg, c, peak, fin: Finance):
    """Annual cost and capex of backup generators (asset.backup), if any."""
    b = cfg.asset.get("backup")
    if not b:
        return 0.0, 0.0, 0.0
    mw = peak * b.get("fraction", 1.0)
    capex = mw * c["backup_capex"] * 1e3
    fom = mw * c["backup_fom"] * 1e3
    return capex, fin.annualize(c["backup_capex"], b.get("life", 25)) * mw * 1e3, fom


def reference_supply(cfg, c: dict, D: np.ndarray, prof, fin: Finance, weights=None) -> dict:
    ref = cfg["reference"]
    t = ref["type"]
    w = np.ones(len(D)) if weights is None else np.asarray(weights, float)
    E = float((D * w).sum()); peak = float(D.max())
    P = prof["lmp"].values * c["lmp_mult"]
    capex = cap_charge = fom = fuel = grid = 0.0
    co2 = 0.0
    if t in ("grid", "grid_backup"):
        grid = float(((np.maximum(P, 0) + c["import_adder"]) * D * w).sum()) + peak * c["demand_charge"] * 12e3
        co2 = E * c["grid_co2"]
    if t == "grid_backup" or (t == "grid" and cfg.asset.get("backup")):
        bc, ba, bf = backup_cost(cfg, c, peak, fin)
        capex += bc; cap_charge += ba; fom += bf
    if t == "onsite_gas":
        mw = float(ref["capacity_mw"]) if ref.get("capacity_mw") else peak * (1 + ref.get("reserve_margin", 0.15))
        capex = mw * c["gas_capex"] * 1e3
        cap_charge = fin.annualize(c["gas_capex"], ref.get("life", 30)) * mw * 1e3
        fom = mw * c["gas_fom"] * 1e3
        fuel = E * (c["heat_rate"] * (c["gas_price"] + c["carbon_price"] * c["co2_t_per_mmbtu"]) + c["gas_vom"])
        co2 = E * c["gas_co2_t_per_mwh"]
    if t == "custom":
        capex = peak * c["custom_capex"] * 1e3
        cap_charge = fin.annualize(c["custom_capex"], ref.get("life", 30)) * peak * 1e3
        fom = peak * c["custom_fom"] * 1e3
        fuel = E * c["custom_var"]
        co2 = E * c["custom_co2"]
    opex = fom + fuel + grid
    annual = cap_charge + opex
    return dict(scenario="REF", label=ref.get("label", t), target=np.nan,
                capex_total=capex, capex_net_itc=capex, fom=fom, fuel=fuel, grid_cost=grid, sales=0.0,
                opex_net=opex, annual_cost=annual, pv_cost=annual * fin.PVF, cost_per_mwh=annual / E,
                energy_mwh=E, peak_mw=peak, co2_t=co2, co2_t_per_mwh=co2 / E,
                hourly_matching=0.0 if t != "custom" else ref.get("clean_share", 0.0),
                grid_import_mwh=E if t in ("grid", "grid_backup") else 0.0,
                gas_mwh=E if t == "onsite_gas" else 0.0, export_mwh=0.0, re_generation_mwh=0.0, annual_re_share=0.0,
                curtailment_mwh=0.0, cap_deficit_mw=0.0, peak_import_mw=peak if t in ("grid", "grid_backup") else 0.0,
                Wcap=0, Scap=0, Pb=0, Eb=0, Pe=0, Pf=0, Eh=0,
                G=(float(ref["capacity_mw"]) if ref.get("capacity_mw") else peak * (1 + ref.get("reserve_margin", 0.15)))
                if t == "onsite_gas" else 0)
