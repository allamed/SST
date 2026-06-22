"""Grille cible commune et utilitaires de reprojection.

Centralise ce qui était dupliqué dans les notebooks 1–8.
"""

from __future__ import annotations

import xarray as xr

from config.defaults import CRS_CIBLE, LAT_T, LON_T


def target_grid() -> tuple[xr.DataArray, xr.DataArray]:
    return LAT_T, LON_T


def harmonize_spatial_dims(da: xr.DataArray) -> xr.DataArray:
    """Renomme latitude/longitude/y/x → lat/lon. Idempotent."""
    rename = {}
    if "lat" not in da.dims:
        if "latitude" in da.dims:
            rename["latitude"] = "lat"
        elif "y" in da.dims:
            rename["y"] = "lat"
    if "lon" not in da.dims:
        if "longitude" in da.dims:
            rename["longitude"] = "lon"
        elif "x" in da.dims:
            rename["x"] = "lon"
    if rename:
        da = da.rename(rename)
    if not {"lat", "lon"}.issubset(da.dims):
        raise ValueError(f"Dimensions spatiales non reconnues : {tuple(da.dims)}")
    return da


def wrap_longitudes(da: xr.DataArray) -> xr.DataArray:
    return da.assign_coords(lon=((da.lon + 180) % 360) - 180).sortby("lon")


def interp_to_target(da: xr.DataArray) -> xr.DataArray:
    return da.interp(lat=LAT_T, lon=LON_T, method="linear").astype("float32")


def set_geotiff_spatial(da: xr.DataArray) -> xr.DataArray:
    """Prépare un DataArray pour `rio.to_raster`."""
    return (
        da.rio.set_spatial_dims(x_dim="lon", y_dim="lat", inplace=False)
        .rio.write_crs(CRS_CIBLE, inplace=False)
    )
