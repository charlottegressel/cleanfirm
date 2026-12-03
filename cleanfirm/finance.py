"""Financial helpers and key performance indicators (KPIs)."""
from __future__ import annotations

import numpy as np


class Finance:
    def __init__(self, cfg):
        f = cfg["finance"]
        self.r = float(f["discount_rate"])
        self.N = int(f["horizon_years"])
        self.repl = float(f.get("replacement_cost_fraction", 0.6))
        self.CRF = self.r * (1 + self.r) ** self.N / ((1 + self.r) ** self.N - 1)
        self.PVF = 1 / self.CRF  # present value of $1/yr over the horizon

    def annualize(self, capex: float, life: float) -> float:
        """Annual capital charge, including replacements within the horizon
        at ``replacement_cost_fraction`` of today's cost."""
        pv, y = capex, life
        while y < self.N:
            pv += capex * self.repl / (1 + self.r) ** y
            y += life
        return pv * self.CRF


def kpis(o: dict, c: dict, D: np.ndarray, prof, fin: Finance, weights=None) -> dict:
    """Indicators for one solved portfolio (real dollars of the cost inputs)."""
    W, S, LMP = prof["wind"].values, prof["solar"].values, prof["lmp"].values
    w = np.ones(len(D)) if weights is None else np.asarray(weights, float)
    capex = {
        "wind": o["Wcap"] * c["wind_capex"] * 1e3,
        "solar": o["Scap"] * c["solar_capex"] * 1e3,
        "battery": (o["Pb"] * c["bat_p"] + o["Eb"] * c["bat_e"]) * 1e3,
        "hydrogen": (o["Pe"] * c["ely_capex"] + o["Pf"] * c["fc_capex"] + o["Eh"] * c["h2s_capex"]) * 1e3,
        "gas": o["G"] * c["gas_capex"] * 1e3,
    }
    itc = capex["battery"] * c["bat_itc"] + capex["hydrogen"] * c["h2_itc"]
    fom = (o["Wcap"] * c["wind_fom"] + o["Scap"] * c["solar_fom"]
           + c["bat_fom_frac"] * (o["Pb"] * c["bat_p"] + o["Eb"] * c["bat_e"])
           + c["h2_fom_frac"] * (o["Pe"] * c["ely_capex"] + o["Pf"] * c["fc_capex"])
           + 0.01 * o["Eh"] * c["h2s_capex"] + o["G"] * c["gas_fom"]) * 1e3
    gasE = (o["gas"] * w).sum()
    mmbtu = gasE * c["heat_rate"]
    fuel = mmbtu * c["gas_price"] + gasE * c["gas_vom"] + c["carbon_price"] * mmbtu * c["co2_t_per_mmbtu"]
    P = LMP * c["lmp_mult"]
    adder = c.get("import_adder", 0.0)
    imp, chg = (o["imp"] * w).sum(), (o["chg"] * w).sum()
    grid = ((o["imp"] * (np.maximum(P, 0) + adder) + o["chg"] * (P + adder)) * w).sum() \
        + o["Imax"] * c.get("demand_charge", 0.0) * 12e3 + o["Cdef"] * c["cap_price"] * 1e3
    sales = (o["exp"] * P * c.get("export_share", 1.0) * w).sum()
    opex = fom + fuel + grid - sales
    co2 = gasE * c["gas_co2_t_per_mwh"] + (imp + chg) * c["grid_co2"]
    E = (D * w).sum()
    re_gen = ((o["Wcap"] * W + o["Scap"] * S) * w).sum()
    return dict(
        capex_total=sum(capex.values()), capex_net_itc=sum(capex.values()) - itc,
        **{"capex_" + k: v for k, v in capex.items()},
        fom=fom, fuel=fuel, grid_cost=grid, sales=sales, opex_net=opex,
        annual_cost=o["annual_cost"], pv_cost=o["annual_cost"] * fin.PVF,
        cost_per_mwh=o["annual_cost"] / E, energy_mwh=E, peak_mw=float(D.max()),
        co2_t=co2, co2_t_per_mwh=co2 / E,
        hourly_matching=1 - (imp + chg + gasE) / E,
        grid_import_mwh=float(imp + chg), gas_mwh=float(gasE), export_mwh=float((o["exp"] * w).sum()),
        re_generation_mwh=float(re_gen), annual_re_share=float(re_gen / E),
        curtailment_mwh=float(max(re_gen - (o["exp"] * w).sum() - ((o["ch"] + o["el"]) * w).sum()
                                  - (np.maximum(D - o["imp"] - o["dis"] - o["fc"] - o["gas"], 0) * w).sum(), 0)),
        cap_deficit_mw=o["Cdef"], peak_import_mw=o["Imax"],
        **{k: o[k] for k in ["Wcap", "Scap", "Pb", "Eb", "Pe", "Pf", "Eh", "G"]},
    )


def compare_to_reference(row: dict, ref: dict, fin: Finance) -> dict:
    """NPV of savings, ROI and simple payback relative to the reference supply."""
    sav = (ref["annual_cost"] - row["annual_cost"]) * fin.PVF
    inc_capex = row["capex_net_itc"] - ref["capex_net_itc"]
    opex_sav = ref["opex_net"] - row["opex_net"]
    payback = inc_capex / opex_sav if (inc_capex > 0 and opex_sav > 0) else (0.0 if inc_capex <= 0 else float("nan"))
    return dict(npv_savings=sav, roi=sav / row["capex_net_itc"] if row["capex_net_itc"] else float("nan"),
                payback_years=payback,
                cost_premium=row["annual_cost"] / ref["annual_cost"] - 1 if ref["annual_cost"] else float("nan"),
                co2_change=row["co2_t"] / ref["co2_t"] - 1 if ref["co2_t"] else float("nan"))
