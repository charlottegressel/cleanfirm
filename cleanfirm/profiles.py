"""Hourly input profiles: wind and solar capacity factors and market prices.

The optimizer reads one processed CSV per weather year with columns
``solar, wind, lmp, month, hour, day`` (8,760 rows, local standard time).
This module builds those files from raw NREL and market data, as described in
``data.build`` of the project config. Use it once per use case:

    python -m cleanfirm build-profiles projects/<project>
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def load_profile(cfg, year) -> pd.DataFrame:
    path = cfg.path(cfg["data"]["profiles"][int(year)])
    df = pd.read_csv(path)
    for c in ["solar", "wind", "lmp", "month", "hour"]:
        if c not in df.columns:
            raise ValueError(f"{path} lacks column '{c}'")
    return df


def _hourly_index(year: int) -> pd.DatetimeIndex:
    idx = pd.date_range(f"{year}-01-01 00:00", f"{year}-12-31 23:00", freq="h")
    return idx[~((idx.month == 2) & (idx.day == 29))]  # 8,760 h every year


def solar_cf(spec: dict, year: int, idx: pd.DatetimeIndex, utc_offset: int, path) -> np.ndarray:
    """NREL NSRDB file (2 header rows) -> AC capacity factor of a single-axis tracking plant."""
    import pvlib

    s = pd.read_csv(path, skiprows=2)
    s["t"] = pd.to_datetime(s[["Year", "Month", "Day", "Hour", "Minute"]].rename(columns=str.lower)) + pd.Timedelta(hours=utc_offset)
    s = (s.set_index("t")[["GHI", "DNI", "DHI", "Temperature", "Wind Speed"]]
         .resample("h").mean().reindex(idx).interpolate().bfill().ffill())
    tz = f"Etc/GMT{-utc_offset:+d}"
    times = idx.tz_localize(tz) + pd.Timedelta(minutes=30)
    loc = pvlib.location.Location(spec["latitude"], spec["longitude"], tz=tz, altitude=spec.get("altitude", 0))
    sp_ = loc.get_solarposition(times)
    tr = pvlib.tracking.singleaxis(sp_["apparent_zenith"], sp_["azimuth"], max_angle=spec.get("max_angle", 55),
                                   backtrack=True, gcr=spec.get("gcr", 0.35)).fillna(0)
    poa = pvlib.irradiance.get_total_irradiance(tr["surface_tilt"], tr["surface_azimuth"], sp_["apparent_zenith"],
                                                sp_["azimuth"], s.DNI.values, s.GHI.values, s.DHI.values,
                                                dni_extra=pvlib.irradiance.get_extra_radiation(times), model="haydavies")
    g = poa["poa_global"].fillna(0).clip(lower=0).values
    tc = pvlib.temperature.faiman(g, s.Temperature.values, s["Wind Speed"].values)
    dcac, loss, inv = spec.get("dc_ac_ratio", 1.3), spec.get("dc_losses", 0.14), spec.get("inverter_eff", 0.98)
    gamma = spec.get("temp_coeff", -0.0035)
    return np.minimum(dcac * g / 1000 * (1 + gamma * (tc - 25)) * (1 - loss) * inv, 1.0)


def wind_cf(spec: dict, year: int, idx: pd.DatetimeIndex, utc_offset: int, path) -> np.ndarray:
    """NREL hourly wind file (1 header row, speeds at two heights) -> capacity factor."""
    w = pd.read_csv(path, skiprows=1)
    w["t"] = pd.to_datetime(w[["Year", "Month", "Day", "Hour", "Minute"]].rename(columns=str.lower)) + pd.Timedelta(hours=utc_offset)
    w = w.set_index("t").reindex(idx).interpolate().bfill().ffill()
    h1, h2 = spec["heights"]
    hub = spec["hub_height"]
    v1, v2 = w[f"wind speed at {h1}m (m/s)"], w[f"wind speed at {h2}m (m/s)"]
    v = v1 + (hub - h1) / (h2 - h1) * (v2 - v1)
    if spec.get("density_correction", True):
        rho = w[f"air pressure at {h1}m (hPa)"] * 100 / (287.05 * (w[f"air temperature at {h1}m (C)"] + 273.15))
        v = v * (rho / 1.225) ** (1 / 3)
    pc = spec["power_curve"]
    return np.interp(v.values, pc["speeds"], pc["power"]) * (1 - spec.get("losses", 0.15))


def prices(spec: dict, year: int, idx: pd.DatetimeIndex, utc_offset: int, cfg) -> tuple[np.ndarray, str]:
    mk = pd.read_csv(cfg.path(spec["file"]))
    mk["t"] = pd.to_datetime(mk[spec["timestamp_col"]]).dt.tz_localize(None) + pd.Timedelta(hours=utc_offset)
    mk = mk.set_index("t")
    col = mk[spec["price_col"]]
    if spec.get("available_col"):
        col = col.where(mk[spec["available_col"]].astype(bool))
    p = col.groupby(level=0).first().reindex(idx)
    src = "hourly"
    if p.isna().mean() > 0.5 and spec.get("fallback_month_hour"):
        mh = pd.read_csv(cfg.path(spec["fallback_month_hour"])).set_index(["local_month", "local_hour"])["mean"]
        p = pd.Series([mh.get((m, h), np.nan) for m, h in zip(idx.month, idx.hour)], index=idx)
        src = "month-hour mean"
    return (p.interpolate().bfill().ffill() * spec.get("dollar_factor", 1.0)).values, src


def build_profiles(cfg) -> None:
    b = cfg["data"]["build"]
    off = int(b.get("utc_offset_hours", 0))
    for year, out in cfg["data"]["profiles"].items():
        year = int(year)
        idx = _hourly_index(year)
        sol = solar_cf(b["solar"], year, idx, off, cfg.path(b["solar"]["files"][year]))
        win = wind_cf(b["wind"], year, idx, off, cfg.path(b["wind"]["files"][year]))
        lmp, src = prices(b["prices"], year, idx, off, cfg)
        df = pd.DataFrame({"solar": sol, "wind": win, "lmp": lmp,
                           "month": idx.month, "hour": idx.hour, "day": idx.day})
        p = cfg.path(out); p.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(p, index=False)
        print(f"{year}: solar CF {sol.mean():.3f}  wind CF {win.mean():.3f}  price mean {lmp.mean():.1f} ({src}) -> {p}")
