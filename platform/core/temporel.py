"""Moyenne mobile des anomalies SST — notebook #8.

La fenêtre est paramétrable (1–12 mois) côté UI ; valeur par défaut = 12.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import xarray as xr

from config.defaults import FENETRE_MOBILE_DEFAULT
from core.grid import set_geotiff_spatial
from core.io_sst import write_netcdf

OUT_DIRNAME = "Moyenne_mobile_{window}mois"
NC_PATTERN = "SST_Anomalies_MoyenneMobile_{window}mois.nc"
TIF_PATTERN = "SST_Anom_MA{window}_{date}.tif"


def compute_moving_average(
    monthly_anomalies: xr.DataArray,
    output_dir: Path,
    window: int = FENETRE_MOBILE_DEFAULT,
    progress=None,
) -> xr.DataArray:
    """Moyenne mobile centrée sur les anomalies mensuelles.

    `min_periods=window` reproduit le comportement du notebook (les bords
    restent NaN tant que la fenêtre n'est pas pleine).
    """
    if not (1 <= window <= 12):
        raise ValueError("La fenêtre doit être entre 1 et 12 mois.")

    out_dir = Path(output_dir) / OUT_DIRNAME.format(window=window)
    out_dir.mkdir(parents=True, exist_ok=True)

    if progress:
        progress(0.2, f"Moyenne mobile {window} mois…")
    mov = (
        monthly_anomalies.rolling(time=window, center=True, min_periods=window)
        .mean(skipna=True)
        .astype("float32")
    )
    mov.name = f"sst_anomaly_moving_mean_{window}m"
    mov.attrs["long_name"] = f"{window}-month moving mean of SST anomalies"
    mov.attrs["units"] = "degree_Celsius"

    if progress:
        progress(0.6, "Écriture NetCDF…")
    write_netcdf(mov, out_dir / NC_PATTERN.format(window=window))

    if progress:
        progress(0.8, "Écriture GeoTIFF mensuels…")
    for t in mov.time.values:
        da = mov.sel(time=t)
        if bool(da.isnull().all()):
            continue
        date = np.datetime_as_string(t, unit="M")
        set_geotiff_spatial(da).rio.to_raster(
            out_dir / TIF_PATTERN.format(window=window, date=date),
            dtype="float32",
            nodata=np.nan,
        )

    if progress:
        progress(1.0, "Moyenne mobile terminée.")
    return mov
