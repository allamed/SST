"""Tendances temporelles — notebook #10 (SST brute) + extension carte pixel-wise.

- `series_trend` : régression linéaire sur une série temporelle 1D (np.array).
- `pixelwise_trend` : régression linéaire pixel par pixel sur un cube
  (time, lat, lon) → carte des pentes °C/an + p-value + R². Optimisé via
  `xarray.apply_ufunc` mais reste O(lat × lon) → mise en cache obligatoire.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
import xarray as xr
from scipy.stats import linregress


@dataclass(frozen=True)
class TrendResult:
    slope_per_year: float
    slope_per_decade: float
    intercept: float
    r_squared: float
    p_value: float
    std_err: float
    trend_line: np.ndarray  # même longueur que la série


def _years_decimal(times: np.ndarray) -> np.ndarray:
    """Convertit des dates (datetime64 ou Timestamp) en années décimales."""
    ts = pd.DatetimeIndex(times)
    return ts.year + (ts.month - 0.5) / 12.0


def series_trend(times: np.ndarray, values: np.ndarray) -> TrendResult:
    years = _years_decimal(times)
    mask = np.isfinite(values)
    if mask.sum() < 3:
        raise ValueError("Au moins 3 points valides sont nécessaires pour la tendance.")
    slope, intercept, r, p, se = linregress(years[mask], values[mask])
    trend_line = intercept + slope * years
    return TrendResult(
        slope_per_year=float(slope),
        slope_per_decade=float(slope * 10),
        intercept=float(intercept),
        r_squared=float(r**2),
        p_value=float(p),
        std_err=float(se),
        trend_line=trend_line,
    )


def _linregress_1d(y: np.ndarray, x: np.ndarray) -> np.ndarray:
    """Helper apply_ufunc : retourne [slope, p, r2] pour une série temporelle."""
    mask = np.isfinite(y)
    if mask.sum() < 3:
        return np.array([np.nan, np.nan, np.nan], dtype="float32")
    s, _, r, p, _ = linregress(x[mask], y[mask])
    return np.array([s, p, r * r], dtype="float32")


def pixelwise_trend(cube: xr.DataArray) -> xr.Dataset:
    """Régression linéaire pixel par pixel sur un cube indexé par `time`.

    Retourne un Dataset avec `slope` (°C/an), `p_value` et `r_squared`,
    sur (lat, lon).
    """
    if "time" not in cube.dims:
        raise ValueError("Le cube doit avoir une dimension `time`.")
    x = _years_decimal(cube.time.values).astype("float64")

    result = xr.apply_ufunc(
        _linregress_1d,
        cube,
        kwargs={"x": x},
        input_core_dims=[["time"]],
        output_core_dims=[["stat"]],
        vectorize=True,
        dask="parallelized",
        output_dtypes=[np.float32],
        dask_gufunc_kwargs={"output_sizes": {"stat": 3}},
    )
    result = result.assign_coords(stat=["slope", "p_value", "r_squared"])
    ds = xr.Dataset(
        {
            "slope": result.sel(stat="slope"),
            "p_value": result.sel(stat="p_value"),
            "r_squared": result.sel(stat="r_squared"),
        }
    )
    ds["slope"].attrs.update(units="degree_Celsius_per_year", long_name="Linear trend slope")
    ds["p_value"].attrs.update(long_name="Trend p-value (linregress)")
    ds["r_squared"].attrs.update(long_name="Trend R-squared")
    return ds


def spatial_mean_series(cube: xr.DataArray) -> tuple[np.ndarray, np.ndarray]:
    """Moyenne spatiale (lat, lon) → série temporelle."""
    serie = cube.mean(dim=("lat", "lon"), skipna=True)
    return serie.time.values, serie.values.astype("float64")
