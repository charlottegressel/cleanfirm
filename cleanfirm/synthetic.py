"""Synthetic site generator.

Creates realistic-looking but entirely artificial hourly profiles (solar and
wind capacity factors, wholesale prices) for demonstrations, tests and
teaching. Nothing is derived from a real site or market: the series come from
simple physical shapes (sun position, seasonal and diurnal wind cycles) plus
seeded random weather, so results are reproducible and freely shareable.

    python -m cleanfirm make-synthetic projects/demo_datacenter
"""
from __future__ import annotations

import numpy as np
import pandas as pd

DAYS_IN_MONTH = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]


def _calendar():
    month = np.repeat(np.arange(1, 13), [d * 24 for d in DAYS_IN_MONTH])
    day = np.concatenate([np.repeat(np.arange(1, d + 1), 24) for d in DAYS_IN_MONTH])
    hour = np.tile(np.arange(24), 365)
    doy = np.repeat(np.arange(365), 24)
    return month, day, hour, doy


def _ar1(n, rho, rng):
    """Unit-variance AR(1) series."""
    e = rng.standard_normal(n) * np.sqrt(1 - rho ** 2)
    x = np.empty(n); x[0] = rng.standard_normal()
    for t in range(1, n):
        x[t] = rho * x[t - 1] + e[t]
    return x


def _calibrate(raw_fn, target, lo=0.2, hi=3.0):
    """Find a scale k so that mean(raw_fn(k)) == target (bisection)."""
    for _ in range(60):
        k = 0.5 * (lo + hi)
        if raw_fn(k).mean() < target:
            lo = k
        else:
            hi = k
    return k


def solar_profile(latitude, rng, target_cf=0.23, cloudiness=0.35):
    month, day, hour, doy = _calendar()
    decl = np.radians(23.44) * np.sin(2 * np.pi * (284 + doy + 1) / 365)
    lat = np.radians(latitude)
    ha = np.radians(15 * (hour + 0.5 - 12))
    cosz = np.sin(lat) * np.sin(decl) + np.cos(lat) * np.cos(decl) * np.cos(ha)
    sun = np.clip(cosz, 0, None) ** 0.45          # single-axis tracking flattens the daily curve
    # day-to-day cloudiness (multi-day weather systems) and hour-to-hour variability
    daily = _ar1(365, 0.55, rng)
    clear_day = 1 / (1 + np.exp(-(daily + 0.8)))  # 0 (overcast) .. 1 (clear)
    clear = np.repeat(clear_day, 24) * (1 - cloudiness * np.clip(rng.standard_normal(8760) * 0.25 + 0.15, 0, 1))
    raw = sun * (0.15 + 0.85 * clear)
    k = _calibrate(lambda k: np.minimum(raw * k, 1.0), target_cf)
    return np.minimum(raw * k, 1.0)


def wind_profile(rng, target_cf=0.40, winter_boost=0.25, night_boost=0.15, persistence=0.98):
    month, day, hour, doy = _calendar()
    seasonal = 1 + winter_boost * np.cos(2 * np.pi * (doy - 15) / 365)
    diurnal = 1 + night_boost * np.cos(2 * np.pi * (hour - 2) / 24)
    synoptic = _ar1(8760, persistence, rng)       # multi-day calm and windy spells
    gust = _ar1(8760, 0.6, rng)
    base = seasonal * diurnal * np.exp(0.30 * synoptic + 0.10 * gust)
    speeds = [0, 3, 4, 5, 6, 7, 8, 9, 10, 10.5, 25, 25.01, 40]
    power = [0, 0, 0.06, 0.14, 0.26, 0.42, 0.61, 0.80, 0.95, 1, 1, 0, 0]
    pc = lambda k: np.interp(base * k, speeds, power) * 0.85
    k = _calibrate(pc, target_cf, 1.0, 20.0)
    return pc(k)


def price_profile(wind, solar, rng, mean_price=30.0, spike_rate=0.004):
    month, day, hour, doy = _calendar()
    seasonal = 1 + 0.18 * np.cos(2 * np.pi * (doy - 200) / 365) + 0.10 * np.cos(4 * np.pi * (doy - 15) / 365)
    diurnal = 1 + 0.35 * np.exp(-((hour - 19) ** 2) / 8) + 0.15 * np.exp(-((hour - 8) ** 2) / 4) - 0.20 * np.exp(-((hour - 3) ** 2) / 6)
    renew = 0.8 * wind + 0.5 * solar
    p = mean_price * seasonal * diurnal * (1.25 - 0.55 * renew) * np.exp(0.18 * _ar1(8760, 0.9, rng))
    spikes = rng.random(8760) < spike_rate * (1 + 2 * (renew < 0.15))
    p = p + spikes * rng.gamma(2.0, 60.0, 8760)
    p = np.where(renew > 0.8, p - rng.gamma(2.0, 6.0, 8760), p)   # occasional negative prices on windy nights
    return p * mean_price / p.mean()


def make_site(seed=0, latitude=41.0, wind_cf=0.40, solar_cf=0.23, mean_price=30.0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    month, day, hour, _ = _calendar()
    s = solar_profile(latitude, rng, solar_cf)
    w = wind_profile(rng, wind_cf)
    p = price_profile(w, s, rng, mean_price)
    return pd.DataFrame({"solar": s, "wind": w, "lmp": p, "month": month, "hour": hour, "day": day})


def make_synthetic(cfg) -> None:
    spec = cfg["data"]["synthetic"]
    for year, path in cfg["data"]["profiles"].items():
        seed = spec.get("seed", 0) + int(year)
        df = make_site(seed, spec.get("latitude", 41.0), spec.get("wind_cf", 0.40),
                       spec.get("solar_cf", 0.23), spec.get("mean_price", 30.0))
        jitter = spec.get("year_to_year", {}).get(int(year), {})
        for col, f in jitter.items():
            df[col] = np.minimum(df[col] * f, 1.0) if col in ("wind", "solar") else df[col] * f
        p = cfg.path(path); p.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(p, index=False)
        print(f"year {year}: solar CF {df.solar.mean():.3f}  wind CF {df.wind.mean():.3f}  "
              f"price mean {df.lmp.mean():.1f}  min {df.lmp.min():.1f}  max {df.lmp.max():.0f} -> {p}")
