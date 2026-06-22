"""Climatologie mensuelle SST — port du notebook #1.

`compute_monthly_climatology` regroupe les NetCDF mensuels en série temporelle
homogène puis agrège par mois calendaire (`groupby('time.month').mean`).
La logique scientifique est strictement identique à celle du notebook.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import xarray as xr

from config.defaults import CRS_CIBLE, VAR_NAME_FALLBACK
from core.dates import list_files_in_period
from core.grid import set_geotiff_spatial
from core.io_sst import load_stack, write_netcdf

OUT_DIRNAME = "Climatologie_mensuelle"
NC_FILENAME = "SST_Climatologie_mensuelle.nc"
TIF_PATTERN = "SST_Climatologie_M{m:02d}.tif"
VAR_NAME = "sst_climatology"


def compute_monthly_climatology(
    source_dir: Path,
    output_dir: Path,
    period_start,
    period_end,
    var_name_guess: str = VAR_NAME_FALLBACK,
    progress=None,
) -> xr.DataArray:
    """Calcule la climatologie mensuelle et écrit NetCDF + 12 GeoTIFF.

    Retourne le DataArray (dim `month` ∈ 1..12).
    """
    source_dir = Path(source_dir)
    output_dir = Path(output_dir) / OUT_DIRNAME
    output_dir.mkdir(parents=True, exist_ok=True)

    files = list_files_in_period(source_dir, period_start, period_end)
    if not files:
        raise RuntimeError("Aucun fichier SST_YYYY_MM.nc trouvé dans la période.")

    if progress:
        progress(0.05, "Lecture et empilement des cartes mensuelles…")
    sst_all = load_stack(files, var_name_guess=var_name_guess)

    if progress:
        progress(0.6, "Agrégation par mois calendaire…")
    clim = (
        sst_all.groupby("time.month")
        .mean(dim="time", skipna=True)
        .astype("float32")
    )
    clim.name = VAR_NAME
    clim.attrs["long_name"] = "Monthly SST Climatology"
    clim.attrs["units"] = "degree_Celsius"

    if progress:
        progress(0.8, "Écriture NetCDF…")
    write_netcdf(clim, output_dir / NC_FILENAME)

    if progress:
        progress(0.9, "Écriture des 12 GeoTIFF…")
    for m in range(1, 13):
        da = clim.sel(month=m)
        set_geotiff_spatial(da).rio.to_raster(
            output_dir / TIF_PATTERN.format(m=m),
            dtype="float32",
            nodata=np.nan,
        )

    if progress:
        progress(1.0, "Terminé.")
    return clim


def load_precomputed_climatology(climatology_dir: Path) -> xr.DataArray:
    """Charge la climatologie depuis un dossier déjà calculé."""
    path = Path(climatology_dir) / NC_FILENAME
    if not path.is_file():
        # Le NetCDF peut aussi être à la racine du dossier (cas d'écrasement).
        path = Path(climatology_dir)
        if path.is_file() and path.suffix == ".nc":
            pass
        else:
            raise FileNotFoundError(f"Climatologie introuvable : {path}")
    ds = xr.open_dataset(path)
    if VAR_NAME in ds.data_vars:
        return ds[VAR_NAME]
    # Premier var avec une dim `month`
    for name, var in ds.data_vars.items():
        if "month" in var.dims:
            return var
    raise ValueError(f"Climatologie : variable avec dim `month` introuvable dans {path}")
