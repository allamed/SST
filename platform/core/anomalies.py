"""Anomalies SST mensuelles et annuelles — port du notebook #2.

Conventions issues du notebook :
- Anomalie mensuelle : SST - climatologie du mois (pixel par pixel).
- Anomalie annuelle  : moyenne pondérée par `days_in_month`.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import xarray as xr

from config.defaults import VAR_NAME_FALLBACK
from core.dates import list_files_in_period, parse_filename
from core.grid import set_geotiff_spatial
from core.io_sst import load_and_prepare_sst, write_netcdf

OUT_DIR_MONTHLY = "Anomalies_mensuelles"
OUT_DIR_ANNUAL = "Anomalies_annuelles"
NC_MONTHLY = "SST_Anomalies_mensuelles.nc"
NC_ANNUAL = "SST_Anomalies_annuelles.nc"
TIF_MONTHLY_PATTERN = "SST_Anomalie_{year}_{month:02d}.tif"
TIF_ANNUAL_PATTERN = "SST_Anomalie_{year}.tif"
VAR_MONTHLY = "sst_anomaly"
VAR_ANNUAL = "sst_anomaly_annual"


def compute_monthly_anomalies(
    source_dir: Path,
    climatology: xr.DataArray,
    output_dir: Path,
    period_start,
    period_end,
    var_name_guess: str = VAR_NAME_FALLBACK,
    progress=None,
) -> xr.DataArray:
    """Calcule les anomalies mensuelles et écrit NetCDF + 1 GeoTIFF par mois.

    `climatology` doit être indexée par `month` (1..12).
    """
    source_dir = Path(source_dir)
    out_dir = Path(output_dir) / OUT_DIR_MONTHLY
    out_dir.mkdir(parents=True, exist_ok=True)

    files = list_files_in_period(source_dir, period_start, period_end)
    if not files:
        raise RuntimeError("Aucun fichier SST_YYYY_MM.nc trouvé dans la période.")

    rasters: list[xr.DataArray] = []
    n = len(files)
    for i, f in enumerate(files):
        parsed = parse_filename(f.name)
        if parsed is None:
            continue
        year, month = parsed
        time_val = np.datetime64(f"{year}-{month:02d}-15", "ns")

        sst = load_and_prepare_sst(f, var_name_guess=var_name_guess)
        if "time" in sst.dims:
            sst = sst.assign_coords(time=[time_val])
        else:
            sst = sst.expand_dims(time=[time_val])

        anom = sst - climatology.sel(month=month)
        anom.name = VAR_MONTHLY
        rasters.append(anom)

        da_tif = anom.isel(time=0)
        set_geotiff_spatial(da_tif).rio.to_raster(
            out_dir / TIF_MONTHLY_PATTERN.format(year=year, month=month),
            dtype="float32",
            nodata=np.nan,
        )

        if progress and i % max(1, n // 30) == 0:
            progress((i + 1) / n * 0.95, f"Anomalies mensuelles {year}-{month:02d}…")

    if not rasters:
        raise RuntimeError("Aucune anomalie mensuelle calculée.")

    anom_all = xr.concat(rasters, dim="time").astype("float32")
    write_netcdf(anom_all, out_dir / NC_MONTHLY)
    if progress:
        progress(1.0, "Anomalies mensuelles terminées.")
    return anom_all


def _weighted_annual_mean(group: xr.DataArray) -> xr.DataArray:
    w = group.time.dt.days_in_month
    return group.weighted(w).mean(dim="time", skipna=True)


def compute_annual_anomalies(
    monthly_anomalies: xr.DataArray,
    output_dir: Path,
    progress=None,
) -> xr.DataArray:
    """Agrège les anomalies mensuelles en anomalies annuelles (moyenne pondérée)."""
    out_dir = Path(output_dir) / OUT_DIR_ANNUAL
    out_dir.mkdir(parents=True, exist_ok=True)

    if progress:
        progress(0.2, "Moyenne pondérée par année…")
    anom_year = (
        monthly_anomalies.groupby("time.year")
        .apply(_weighted_annual_mean)
        .astype("float32")
    )
    anom_year.name = VAR_ANNUAL
    anom_year.attrs["long_name"] = "Annual SST anomaly"
    anom_year.attrs["units"] = "degree_Celsius"

    write_netcdf(anom_year, out_dir / NC_ANNUAL)

    if progress:
        progress(0.7, "Écriture GeoTIFF annuels…")
    for y in anom_year.year.values:
        da = anom_year.sel(year=y)
        set_geotiff_spatial(da).rio.to_raster(
            out_dir / TIF_ANNUAL_PATTERN.format(year=int(y)),
            dtype="float32",
            nodata=np.nan,
        )

    if progress:
        progress(1.0, "Anomalies annuelles terminées.")
    return anom_year


def load_precomputed_monthly_anomalies(nc_path: Path) -> xr.DataArray:
    ds = xr.open_dataset(nc_path)
    if VAR_MONTHLY in ds.data_vars:
        return ds[VAR_MONTHLY]
    for name, var in ds.data_vars.items():
        if "time" in var.dims:
            return var
    raise ValueError(f"Anomalies mensuelles : variable temporelle introuvable dans {nc_path}")
