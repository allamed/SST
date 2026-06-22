"""Tests unitaires sur la grille cible et les helpers de reprojection."""

from __future__ import annotations

import numpy as np
import xarray as xr

from config.defaults import LAT_MAX, LAT_MIN, LON_MAX, LON_MIN, RES
from core.grid import (
    harmonize_spatial_dims,
    interp_to_target,
    target_grid,
    wrap_longitudes,
)


def test_target_grid_shape_and_bounds():
    lat, lon = target_grid()
    assert lat.dims == ("lat",)
    assert lon.dims == ("lon",)
    np.testing.assert_allclose(lat.values[0], LAT_MAX, atol=1e-9)
    np.testing.assert_allclose(lat.values[-1], LAT_MIN, atol=1e-9)
    np.testing.assert_allclose(lon.values[0], LON_MIN, atol=1e-9)
    np.testing.assert_allclose(lon.values[-1], LON_MAX, atol=1e-9)
    np.testing.assert_allclose(np.diff(lat.values).mean(), -RES, atol=1e-9)
    np.testing.assert_allclose(np.diff(lon.values).mean(), RES, atol=1e-9)


def test_harmonize_renames_latitude_longitude():
    da = xr.DataArray(
        np.zeros((3, 3)),
        dims=("latitude", "longitude"),
        coords={"latitude": [1, 2, 3], "longitude": [10, 11, 12]},
    )
    out = harmonize_spatial_dims(da)
    assert set(out.dims) == {"lat", "lon"}


def test_harmonize_renames_y_x():
    da = xr.DataArray(
        np.zeros((3, 3)),
        dims=("y", "x"),
        coords={"y": [1, 2, 3], "x": [10, 11, 12]},
    )
    out = harmonize_spatial_dims(da)
    assert set(out.dims) == {"lat", "lon"}


def test_wrap_longitudes_to_minus180_180():
    da = xr.DataArray(
        np.zeros((3,)),
        dims=("lon",),
        coords={"lon": [350.0, 10.0, 200.0]},
    )
    out = wrap_longitudes(da)
    # Les longitudes doivent être dans [-180, 180]
    assert out.lon.values.min() >= -180
    assert out.lon.values.max() <= 180


def test_interp_to_target_shape():
    # Source basse résolution
    src_lat = np.linspace(LAT_MAX, LAT_MIN, 20)
    src_lon = np.linspace(LON_MIN, LON_MAX, 25)
    da = xr.DataArray(
        np.ones((20, 25), dtype="float32"),
        dims=("lat", "lon"),
        coords={"lat": src_lat, "lon": src_lon},
    )
    out = interp_to_target(da)
    expected_lat = int(round((LAT_MAX - LAT_MIN) / RES)) + 1
    expected_lon = int(round((LON_MAX - LON_MIN) / RES)) + 1
    assert out.shape == (expected_lat, expected_lon)
    assert out.dtype == np.float32
