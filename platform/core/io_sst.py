"""Lecture et écriture des données SST (NetCDF / GeoTIFF).

`load_and_prepare_sst` est la fonction qui était dupliquée dans les notebooks
1–8 — reprise telle quelle (logique scientifique inchangée), réorganisée pour
réutiliser `core.grid`.
"""

from __future__ import annotations

import warnings
from pathlib import Path

import numpy as np
import rioxarray  # noqa: F401 — enregistre l'accessor .rio sur xarray
import xarray as xr

from config.defaults import (
    CRS_CIBLE,
    NETCDF_ENGINE,
    VAR_NAME_FALLBACK,
)
from core.grid import (
    harmonize_spatial_dims,
    interp_to_target,
    set_geotiff_spatial,
    wrap_longitudes,
)

warnings.filterwarnings("ignore", message="Degrees of freedom <= 0")


def _select_sst_variable(ds: xr.Dataset, var_name_guess: str) -> xr.DataArray:
    if "sst" in ds.data_vars:
        return ds["sst"]
    if "SST" in ds.data_vars:
        return ds["SST"]
    if var_name_guess in ds.data_vars:
        return ds[var_name_guess].rename("sst")
    raise ValueError(f"SST introuvable dans le dataset (vars: {list(ds.data_vars)})")


def load_and_prepare_sst(
    nc_file: Path,
    var_name_guess: str = VAR_NAME_FALLBACK,
) -> xr.DataArray:
    """Charge un NetCDF SST mensuel, harmonise dims/CRS, interpole sur grille cible."""
    ds = xr.open_dataset(nc_file, decode_cf=True, engine=NETCDF_ENGINE)
    sst = _select_sst_variable(ds, var_name_guess)
    sst = harmonize_spatial_dims(sst)
    sst = wrap_longitudes(sst)
    sst = sst.rio.write_crs(CRS_CIBLE, inplace=False)
    return interp_to_target(sst)


def load_stack(
    files: list[Path], var_name_guess: str = VAR_NAME_FALLBACK
) -> xr.DataArray:
    """Concatène une liste de NetCDF mensuels sur l'axe temps (jour 15 du mois)."""
    rasters: list[xr.DataArray] = []
    for f in files:
        from core.dates import parse_filename

        parsed = parse_filename(f.name)
        if parsed is None:
            continue
        year, month = parsed
        time_val = np.datetime64(f"{year}-{month:02d}-15", "ns")
        sst = load_and_prepare_sst(f, var_name_guess)
        if "time" in sst.dims:
            sst = sst.assign_coords(time=[time_val])
        else:
            sst = sst.expand_dims(time=[time_val])
        rasters.append(sst)
    if not rasters:
        raise RuntimeError("Aucun fichier SST valide à empiler")
    return xr.concat(rasters, dim="time")


def write_netcdf(da: xr.DataArray, path: Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    da.to_netcdf(path, engine=NETCDF_ENGINE)
    return path


def write_geotiff(da: xr.DataArray, path: Path) -> Path:
    """Écrit un GeoTIFF float32, NoData = NaN."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    set_geotiff_spatial(da).rio.to_raster(path, dtype="float32", nodata=np.nan)
    return path
