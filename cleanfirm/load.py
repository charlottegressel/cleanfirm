"""Hourly load (or duty) profile of the asset.

``asset.load.type`` selects how the 8,760-hour profile is built:

flat     constant demand with optional diurnal and seasonal swings
         (data centers, electrolysers, continuous process loads)
           mw, diurnal_amplitude, diurnal_peak_hour, seasonal_amplitude, seasonal_peak_month
shape    a base MW scaled by 12 monthly and 24 hourly factors, optional weekend factor
         (factories, campuses, commercial loads)
           mw, monthly: [12], hourly: [24], weekend_factor
windows  a plant that runs at ``mw`` only in some hours: seasonal hour counts placed in
         time-of-day windows, preferably when local wind/solar is low (peakers,
         seasonal or shift-based assets)
           mw, seasons, windows, hours | levels, resource_weight, resource_mix
csv      an hourly file (8,760 rows) with a column ``mw``
           file, column (no file: column of the weather-year profile CSV)

``asset.load.levels`` defines alternative levels for sensitivity analysis. For
``windows`` they are hour sets (see duty.py); for the other types each level is
a dict of overrides, e.g. ``{high: {mw: 360}}`` or ``{low: {scale: 0.8}}``.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .duty import _resolve_levels, season_of, window_scores


def _flat(spec, prof):
    h, m = prof["hour"].values, prof["month"].values
    f = 1 + spec.get("diurnal_amplitude", 0) * np.cos(2 * np.pi * (h - spec.get("diurnal_peak_hour", 15)) / 24)
    f = f + spec.get("seasonal_amplitude", 0) * np.cos(2 * np.pi * (m - spec.get("seasonal_peak_month", 7)) / 12)
    return spec["mw"] * f


def _shape(spec, prof):
    h, m = prof["hour"].values, prof["month"].values
    mon = np.asarray(spec.get("monthly", [1] * 12), float)
    hr = np.asarray(spec.get("hourly", [1] * 24), float)
    D = spec["mw"] * mon[m - 1] * hr[h]
    if "weekend_factor" in spec:
        dow = (np.arange(len(D)) // 24) % 7          # day 0 = Monday by convention
        D = np.where(dow >= 5, D * spec["weekend_factor"], D)
    return D


def _windows(spec, prof, level):
    season = season_of(prof["month"].values, spec["seasons"])
    ws = window_scores(prof["hour"].values, season, spec["windows"])
    mix = spec.get("resource_mix", {"wind": 0.6, "solar": 0.4})
    ren = mix["wind"] * prof["wind"].values + mix["solar"] * prof["solar"].values
    need = ws + spec.get("resource_weight", 1.5) * (1 - ren / ren.max())
    if "levels" in spec:
        hours = _resolve_levels(spec["levels"], spec["mw"])[level]
    else:
        hours = spec["hours"]
    D = np.zeros(len(prof))
    for s, n in hours.items():
        ix = np.where(season == s)[0]
        D[ix[np.argsort(-need[ix])[: int(n)]]] = spec["mw"]
    return D


def _csv(spec, cfg, prof=None):
    # ``file`` omitted: the load column is read from the weather-year profile CSV
    # (lets the load change with the weather year, e.g. temperature-driven cooling)
    df = prof if not spec.get("file") else pd.read_csv(cfg.path(spec["file"]))
    v = pd.to_numeric(df[spec.get("column", "mw")], errors="coerce").fillna(0).values
    if len(v) != 8760:
        raise ValueError(f"{spec.get('file', 'profile')}: expected 8,760 rows, found {len(v)}")
    return np.clip(v, 0, None)


def load_levels(cfg) -> list[str]:
    spec = cfg.asset["load"]
    if spec["type"] == "windows" and "levels" in spec:
        return [k for k in spec["levels"] if not spec["levels"][k].get("hidden")]
    return ["base"] + [k for k in spec.get("levels", {})]


def build_load(cfg, prof: pd.DataFrame, level: str = "base") -> np.ndarray:
    spec = dict(cfg.asset["load"])
    t = spec["type"]
    if t == "windows":
        return _windows(spec, prof, level)
    if level != "base":
        ov = dict(spec.get("levels", {}).get(level, {}))
        scale = ov.pop("scale", 1.0)
        spec.update(ov)
    else:
        scale = 1.0
    if t == "flat":
        D = _flat(spec, prof)
    elif t == "shape":
        D = _shape(spec, prof)
    elif t == "csv":
        D = _csv(spec, cfg, prof)
    else:
        raise ValueError(f"unknown load type '{t}'")
    return np.clip(D * scale, 0, None)


def firm_requirement(cfg, D) -> float | None:
    """Accredited MW the portfolio must provide, or None.

    ``asset.firm_capacity``: "none" (default for grid-connected portfolios),
    "peak" (peak load × gas accreditation, like-for-like with a firm plant),
    or a number of MW.
    """
    fc = cfg.asset.get("firm_capacity", "none")
    if fc in (None, "none", False):
        return None
    if fc == "peak":
        return float(D.max()) * cfg.costs("base")["acc"]["gas"]
    return float(fc)
