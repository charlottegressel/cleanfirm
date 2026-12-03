"""Hourly capacity-expansion linear program for an on-site / dedicated portfolio.

Given an asset's hourly load ``D`` (MW), the program chooses capacities and
hourly operation of wind, solar, batteries, hydrogen and (optionally) gas
generation, together with grid imports and exports, at least annualized cost.

Decision variables
  capacities : Wcap, Scap (MW); Pb (MW) / Eb (MWh) battery; Pe / Pf (MW)
               electrolyzer / fuel cell; Eh (MWh) hydrogen storage; G (MW) gas;
               Cdef (MW) accredited-capacity deficit; Bacc (MW) accredited battery
               power; Imax (MW) peak grid import (demand charge)
  hourly     : ch, dis, soc (battery); el, fc, h2 (hydrogen); gas (generation);
               imp (grid import serving the load); chg (grid import charging the
               battery); exp (export of surplus renewable output)

Key constraints (see docs/methodology.md)
  * supply = load + charging + electrolysis + exports, every hour (surplus curtailed)
  * hourly matching: grid and gas energy <= (1 - X) of consumption, i.e. at least
    a share X of every MWh consumed is supplied by the asset's own clean resources
  * optional firm-capacity requirement (accredited MW), annual renewable matching,
    off-grid operation (no imports / exports), fixed capacities
"""
from __future__ import annotations

import os
import time

import numpy as np
import scipy.sparse as sp
from scipy.optimize import linprog

from .config import TECH_ALIASES
from .finance import Finance

METHOD = os.environ.get("CLEANFIRM_SOLVER", "highs-ipm")
SCALARS = ["Wcap", "Scap", "Pb", "Eb", "Pe", "Pf", "Eh", "G", "Cdef", "Bacc", "Imax"]
HOURLY = ["ch", "dis", "soc", "el", "fc", "h2", "gas", "imp", "chg", "exp"]


def solve(D, c, prof, fin: Finance, techs=(), matching=None, grid_import=True, grid_export=True,
          grid_charge=True, charge_counts_as_grid=True, charge_off_duty_only=False, firm_mw=None, annual_match=False,
          fixed_capacities=None, weights=None, dt=1.0, block=None, method=None):
    """Least-cost portfolio serving load ``D``.

    Parameters
    ----------
    D : array (T,) load in MW (0 in hours when the asset does not need power)
    c : cost dictionary (``Config.costs(case)``)
    prof : DataFrame with ``wind``, ``solar`` (capacity factors) and ``lmp`` ($/MWh)
    techs : any of "wind", "solar", "battery", "hydrogen", "gas"
    matching : minimum hourly-matching (24/7 clean) share, 0-1; None = no constraint
    grid_import / grid_export : allow imports / exports (both False = off-grid)
    grid_charge : allow grid imports to charge the battery
    charge_counts_as_grid : grid charging counts against the matching target
    charge_off_duty_only : grid charging only in hours with zero load (duty-type assets such as peakers)
    firm_mw : accredited firm capacity the portfolio must provide (None = not required)
    annual_match : annual renewable output >= all grid energy + clean energy consumed
    fixed_capacities : {capacity name: value} to evaluate a given design
    weights, dt, block : coarse time-step / representative-period options (see fast.py)
    """
    t0 = time.time()
    techs = {TECH_ALIASES[t] for t in techs}
    W, S, LMP = prof["wind"].values, prof["solar"].values, prof["lmp"].values
    T = len(D)
    w = np.ones(T) if weights is None else np.asarray(weights, float)
    B = T if block is None else int(block)
    idx, n = {}, 0
    for k in SCALARS:
        idx[k] = (n, 1); n += 1
    for k in HOURLY:
        idx[k] = (n, T); n += T
    nv = n

    def col(k, t=None):
        o, _ = idx[k]
        return o if t is None else o + t

    # ---------------------------------------------------------------- costs
    a = fin.annualize
    cost = np.zeros(nv)
    cost[col("Wcap")] = (a(c["wind_capex"], 30) + c["wind_fom"]) * 1e3
    cost[col("Scap")] = (a(c["solar_capex"], 30) + c["solar_fom"]) * 1e3
    cost[col("Pb")] = (a(c["bat_p"] * (1 - c["bat_itc"]), c["bat_life"]) + c["bat_fom_frac"] * c["bat_p"]) * 1e3
    cost[col("Eb")] = (a(c["bat_e"] * (1 - c["bat_itc"]), c["bat_life"]) + c["bat_fom_frac"] * c["bat_e"]) * 1e3
    cost[col("Pe")] = (a(c["ely_capex"] * (1 - c["h2_itc"]), c["ely_life"]) + c["h2_fom_frac"] * c["ely_capex"]) * 1e3
    cost[col("Pf")] = (a(c["fc_capex"] * (1 - c["h2_itc"]), c["fc_life"]) + c["h2_fom_frac"] * c["fc_capex"]) * 1e3
    cost[col("Eh")] = (a(c["h2s_capex"] * (1 - c["h2_itc"]), 30) + 0.01 * c["h2s_capex"]) * 1e3
    cost[col("G")] = (a(c["gas_capex"], 30) + c["gas_fom"]) * 1e3
    cost[col("Cdef")] = c["cap_price"] * 1e3
    cost[col("Imax")] = c.get("demand_charge", 0.0) * 12 * 1e3          # $/kW-month -> $/MW-yr
    gvar = c["heat_rate"] * (c["gas_price"] + c["carbon_price"] * c["co2_t_per_mmbtu"]) + c["gas_vom"]
    P = LMP * c["lmp_mult"]
    adder = c.get("import_adder", 0.0)
    o = col("gas"); cost[o:o + T] = gvar * w
    o = col("imp"); cost[o:o + T] = (np.maximum(P, 0) + adder) * w
    o = col("chg"); cost[o:o + T] = (P + adder) * w
    o = col("exp"); cost[o:o + T] = -P * c.get("export_share", 1.0) * w

    # --------------------------------------------------------------- bounds
    lb = np.zeros(nv); ub = np.full(nv, np.inf)

    def fixzero(*ks):
        for k in ks:
            o, sz = idx[k]; ub[o:o + sz] = 0

    o = col("imp"); ub[o:o + T] = D
    if "wind" not in techs: fixzero("Wcap")
    if "solar" not in techs: fixzero("Scap")
    if "bat" not in techs: fixzero("Pb", "Eb", "ch", "dis", "soc", "Bacc")
    if "h2" not in techs: fixzero("Pe", "Pf", "Eh", "el", "fc", "h2")
    if "gas" not in techs: fixzero("G", "gas")
    if not grid_import: fixzero("imp", "chg", "Imax")
    if not grid_charge: fixzero("chg")
    if charge_off_duty_only:
        o = col("chg"); ub[o:o + T] = np.where(D > 0, 0, ub[o:o + T])
    if not grid_export: fixzero("exp")
    if firm_mw is None: fixzero("Cdef")
    for name, value in (fixed_capacities or {}).items():
        if name not in SCALARS:
            raise ValueError(f"cannot fix unknown capacity {name}")
        lb[col(name)] = ub[col(name)] = float(value)

    # ---------------------------------------------- equalities (storage)
    rows, cols, vals, beq = [], [], [], []
    r = 0
    eta = np.sqrt(c["bat_rte"])
    for t in range(T):
        tn = (t // B) * B + ((t + 1) % B)
        for cc, vv in [(col("soc", tn), 1), (col("soc", t), -1), (col("ch", t), -eta * dt), (col("dis", t), dt / eta)]:
            rows.append(r); cols.append(cc); vals.append(vv)
        beq.append(0); r += 1
        for cc, vv in [(col("h2", tn), 1), (col("h2", t), -1), (col("el", t), -c["ely_eff"] * dt), (col("fc", t), dt / c["fc_eff"])]:
            rows.append(r); cols.append(cc); vals.append(vv)
        beq.append(0); r += 1
    Aeq = sp.csr_matrix((vals, (rows, cols)), shape=(r, nv))

    # --------------------------------------------------------- inequalities
    rows, cols, vals, bub = [], [], [], []
    r = 0

    def le(entries, b):
        nonlocal r
        for cc, vv in entries:
            rows.append(r); cols.append(cc); vals.append(vv)
        bub.append(b); r += 1

    for t in range(T):
        le([(col("ch", t), 1), (col("el", t), 1), (col("exp", t), 1), (col("Wcap"), -W[t]), (col("Scap"), -S[t]),
            (col("dis", t), -1), (col("fc", t), -1), (col("gas", t), -1), (col("imp", t), -1), (col("chg", t), -1)], -D[t])
        le([(col("ch", t), 1), (col("Pb"), -1)], 0)
        le([(col("chg", t), 1), (col("ch", t), -1)], 0)          # grid energy only into the battery
        le([(col("dis", t), 1), (col("Pb"), -1)], 0)
        le([(col("soc", t), 1), (col("Eb"), -1)], 0)
        le([(col("el", t), 1), (col("Pe"), -1)], 0)
        le([(col("fc", t), 1), (col("Pf"), -1)], 0)
        le([(col("h2", t), 1), (col("Eh"), -1)], 0)
        le([(col("gas", t), 1), (col("G"), -1)], 0)
        le([(col("exp", t), 1), (col("Wcap"), -W[t]), (col("Scap"), -S[t])], 0)   # only renewable surplus is exported
        if grid_import:
            le([(col("imp", t), 1), (col("chg", t), 1), (col("Imax"), -1)], 0)

    if firm_mw is not None:
        A = c["acc"]
        le([(col("Wcap"), -A["wind"]), (col("Scap"), -A["solar"]), (col("Bacc"), -A["battery"]),
            (col("Pf"), -A["fuel_cell"]), (col("G"), -A["gas"]), (col("Cdef"), -1)], -float(firm_mw))
        le([(col("Bacc"), 1), (col("Pb"), -1)], 0)
        le([(col("Bacc"), 1), (col("Eb"), -1.0 / A.get("storage_hours", 4))], 0)

    E = float((D * w).sum())
    if matching is not None:
        ent = [(col("imp", t), w[t]) for t in range(T)] + [(col("gas", t), w[t]) for t in range(T)]
        if charge_counts_as_grid:
            ent += [(col("chg", t), w[t]) for t in range(T)]
        le(ent, (1 - matching) * E)
    if annual_match:
        ent = [(col("Wcap"), -(W * w).sum()), (col("Scap"), -(S * w).sum())]
        ent += [(col("chg", t), w[t]) for t in range(T)] + [(col("imp", t), -w[t]) for t in range(T)]
        le(ent, -E)
    Aub = sp.csr_matrix((vals, (rows, cols)), shape=(r, nv))

    res = linprog(cost, A_ub=Aub, b_ub=np.array(bub), A_eq=Aeq, b_eq=np.array(beq),
                  bounds=np.c_[lb, ub], method=method or METHOD)
    if res.status != 0:
        return dict(status=res.message)
    x = res.x
    out = {k: float(x[col(k)]) for k in SCALARS}
    for k in HOURLY:
        out[k] = x[col(k):col(k) + T]
    out.update(annual_cost=res.fun, solve_s=time.time() - t0, status="ok")
    return out
