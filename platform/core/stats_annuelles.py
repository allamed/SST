"""Statistiques annuelles SST (moyenne, écart-type, médiane) — notebooks #3 et #4.

- Moyenne annuelle : moyenne pondérée par `days_in_month` (cf. notebook #3).
- Écart-type annuel : `std` non pondéré sur les 12 cartes mensuelles de l'année
  (cf. notebook #3 — la dim `time` y est même reconstruite artificiellement).
- Médiane annuelle : `groupby('time.year').median()` (cf. notebook #4).

`compute_annual_*` retournent un DataArray indexé par `year` et écrivent
NetCDF + 1 GeoTIFF par année.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import xarray as xr

from config.defaults import VAR_NAME_FALLBACK
from core.dates import list_files_in_period
from core.grid import set_geotiff_spatial
from core.io_sst import load_stack, write_netcdf

OUT_DIR_MEAN = "Moyenne_annuelle"
OUT_DIR_STD = "Ecart_type_annuelle"
OUT_DIR_MEDIAN = "Mediane_annuelle_SST"


def _load_period_stack(
    source_dir: Path,
    period_start,
    period_end,
    var_name_guess: str,
) -> xr.DataArray:
    files = list_files_in_period(source_dir, period_start, period_end)
    if not files:
        raise RuntimeError("Aucun fichier SST_YYYY_MM.nc trouvé dans la période.")
    return load_stack(files, var_name_guess=var_name_guess)


def compute_annual_mean(
    source_dir: Path,
    output_dir: Path,
    period_start,
    period_end,
    var_name_guess: str = VAR_NAME_FALLBACK,
    progress=None,
) -> xr.DataArray:
    if progress:
        progress(0.1, "Empilement des cartes mensuelles…")
    sst_all = _load_period_stack(source_dir, period_start, period_end, var_name_guess)

    if progress:
        progress(0.5, "Moyenne annuelle pondérée par jours du mois…")
    mean = (
        sst_all.groupby("time.year")
        .apply(lambda g: g.weighted(g.time.dt.days_in_month).mean(dim="time", skipna=True))
        .astype("float32")
    )
    mean.name = "sst"
    mean.attrs.update(units="degree_Celsius", long_name="Annual mean SST (weighted)")

    out_dir = Path(output_dir) / OUT_DIR_MEAN
    out_dir.mkdir(parents=True, exist_ok=True)

    if progress:
        progress(0.75, "Écriture NetCDF/GeoTIFF par année…")
    for y in mean.year.values:
        da = mean.sel(year=y)
        write_netcdf(da, out_dir / f"SST_{int(y)}_mean.nc")
        set_geotiff_spatial(da).rio.to_raster(
            out_dir / f"SST_{int(y)}_mean.tif", dtype="float32", nodata=np.nan
        )

    if progress:
        progress(1.0, "Moyenne annuelle terminée.")
    return mean


def compute_annual_std(
    source_dir: Path,
    output_dir: Path,
    period_start,
    period_end,
    var_name_guess: str = VAR_NAME_FALLBACK,
    progress=None,
) -> xr.DataArray:
    if progress:
        progress(0.1, "Empilement des cartes mensuelles…")
    sst_all = _load_period_stack(source_dir, period_start, period_end, var_name_guess)

    if progress:
        progress(0.5, "Écart-type annuel…")
    std = (
        sst_all.groupby("time.year")
        .std(dim="time", skipna=True)
        .astype("float32")
    )
    std.name = "sst_std"
    std.attrs.update(units="degree_Celsius", long_name="Annual SST standard deviation")

    out_dir = Path(output_dir) / OUT_DIR_STD
    out_dir.mkdir(parents=True, exist_ok=True)

    if progress:
        progress(0.75, "Écriture NetCDF/GeoTIFF par année…")
    for y in std.year.values:
        da = std.sel(year=y)
        write_netcdf(da, out_dir / f"SST_{int(y)}_STD.nc")
        set_geotiff_spatial(da).rio.to_raster(
            out_dir / f"SST_{int(y)}_STD.tif", dtype="float32", nodata=np.nan
        )

    if progress:
        progress(1.0, "Écart-type annuel terminé.")
    return std


def compute_annual_median(
    source_dir: Path,
    output_dir: Path,
    period_start,
    period_end,
    var_name_guess: str = VAR_NAME_FALLBACK,
    progress=None,
) -> xr.DataArray:
    if progress:
        progress(0.1, "Empilement des cartes mensuelles…")
    sst_all = _load_period_stack(source_dir, period_start, period_end, var_name_guess)

    if progress:
        progress(0.5, "Médiane annuelle…")
    median = (
        sst_all.groupby("time.year")
        .median(dim="time", skipna=True)
        .astype("float32")
    )
    median.name = "sst_median"
    median.attrs.update(units="degree_Celsius", long_name="Annual median SST")

    out_dir = Path(output_dir) / OUT_DIR_MEDIAN
    out_dir.mkdir(parents=True, exist_ok=True)
    write_netcdf(median, out_dir / "SST_Mediane_annuelle.nc")

    if progress:
        progress(0.75, "Écriture GeoTIFF par année…")
    for y in median.year.values:
        da = median.sel(year=y)
        set_geotiff_spatial(da).rio.to_raster(
            out_dir / f"SST_Mediane_{int(y)}.tif", dtype="float32", nodata=np.nan
        )

    if progress:
        progress(1.0, "Médiane annuelle terminée.")
    return median
