"""Helpers for "windows" load profiles (assets that run only in some hours).

The plant is assumed to run at full capacity in a set number of hours per
season. Within each season, hours are ranked by a score that combines
(i) time-of-day operating windows described by the utility and
(ii) low local wind/solar availability, so that the alternatives are tested on
the hardest hours.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def season_of(months: np.ndarray, seasons: dict) -> np.ndarray:
    out = np.full(len(months), "", dtype=object)
    for name, ms in seasons.items():
        out[np.isin(months, ms)] = name
    if (out == "").any():
        raise ValueError("some months are not assigned to a season")
    return out


def window_scores(hours: np.ndarray, season: np.ndarray, windows: dict) -> np.ndarray:
    """Score of each hour from [first_hour, last_hour, score] windows (inclusive).
    If windows overlap, the highest score applies."""
    ws = np.zeros(len(hours))
    for s, wins in windows.items():
        m = season == s
        for h0, h1, sc in wins:
            hm = (hours >= h0) & (hours <= h1)
            ws[m & hm] = np.maximum(ws[m & hm], sc)
    return ws


def _resolve_levels(levels: dict, capacity: float) -> dict:
    """Turn level definitions into explicit seasonal hour counts.

    Supported forms:
      hours: {season: n, ...}
      interpolate: {energy_mwh: E, from: <level>, to: <level>}
      scale: {from: <level>, total_hours: H}
    """
    out = {}
    pending = dict(levels)
    for _ in range(len(levels) + 1):
        for name, spec in list(pending.items()):
            if "hours" in spec:
                out[name] = {k: int(v) for k, v in spec["hours"].items()}
            elif "interpolate" in spec:
                ip = spec["interpolate"]
                if ip["from"] not in out or ip["to"] not in out:
                    continue
                lo, hi = out[ip["from"]], out[ip["to"]]
                target_h = ip["energy_mwh"] / capacity
                a = (target_h - sum(lo.values())) / (sum(hi.values()) - sum(lo.values()))
                out[name] = {k: int(round(lo[k] + a * (hi[k] - lo[k]))) for k in lo}
            elif "scale" in spec:
                sc = spec["scale"]
                if sc["from"] not in out:
                    continue
                src = out[sc["from"]]
                tot = sc["total_hours"]
                raw = {k: v * tot / sum(src.values()) for k, v in src.items()}
                res = {k: int(v) for k, v in raw.items()}
                for k in sorted(raw, key=lambda k: -(raw[k] - int(raw[k])))[: tot - sum(res.values())]:
                    res[k] += 1
                out[name] = res
            else:
                raise ValueError(f"duty level '{name}' has no hours/interpolate/scale")
            pending.pop(name)
        if not pending:
            break
    if pending:
        raise ValueError(f"could not resolve duty levels: {list(pending)}")
    return out
