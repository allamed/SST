"""Indicateurs climatiques annuels — notebooks #5, #6, #7.

- #5 : fréquence annuelle de dépassement d'un seuil thermique.
- #6 : percentiles annuels de la SST.
- #7 : percentiles annuels des anomalies SST.

Le seuil et la liste de percentiles sont des paramètres UI (cf.
`config.defaults` pour les valeurs par défaut).

#6/#7 sont calculés **année par année** : avec ~480 mois × 1701×2401 pixels,
charger le cube complet (8 Go) puis appeler `groupby('time.year').quantile`
déclenche ~500 M appels à `nanpercentile` et explose RAM + CPU. Loi par
année : RAM ~200 Mo, temps ~10× plus rapide.
"""

from __future__ import annotations

import warnings
from pathlib import Path

import numpy as np
import xarray as xr

from config.defaults import (
    PERCENTILES_DEFAULT,
    SEUIL_THERMIQUE_DEFAULT,
    VAR_NAME_FALLBACK,
)
from core.dates import list_files_in_period, parse_filename
from core.grid import set_geotiff_spatial
from core.io_sst import load_stack, write_netcdf

OUT_DIR_FREQ = "Frequence_annuelle_SST"
OUT_DIR_PCT_SST = "Percentiles_annuels_SST"
OUT_DIR_PCT_ANOM = "Percentiles_annuels_Anomaly"


def compute_annual_frequency(
    source_dir: Path,
    output_dir: Path,
    period_start,
    period_end,
    threshold: float = SEUIL_THERMIQUE_DEFAULT,
    var_name_guess: str = VAR_NAME_FALLBACK,
    progress=None,
) -> xr.DataArray:
    if progress:
        progress(0.1, "Empilement des cartes mensuelles…")
    files = list_files_in_period(source_dir, period_start, period_end)
    if not files:
        raise RuntimeError("Aucun fichier SST_YYYY_MM.nc trouvé dans la période.")
    sst_all = load_stack(files, var_name_guess=var_name_guess)

    if progress:
        progress(0.5, "Fréquence de dépassement du seuil…")
    valid = sst_all.notnull()
    exceed = (sst_all > threshold) & valid
    freq = (
        exceed.groupby("time.year").sum(dim="time")
        / valid.groupby("time.year").sum(dim="time")
    ).astype("float32")
    freq.name = "sst_frequency"
    freq.attrs["description"] = f"Annual frequency SST > {threshold} °C"
    freq.attrs["units"] = "fraction_of_year"

    out_dir = Path(output_dir) / OUT_DIR_FREQ
    out_dir.mkdir(parents=True, exist_ok=True)
    write_netcdf(freq, out_dir / f"SST_Frequence_annuelle_gt_{threshold:g}C.nc")

    if progress:
        progress(0.8, "Écriture GeoTIFF par année…")
    for y in freq.year.values:
        da = freq.sel(year=y)
        set_geotiff_spatial(da).rio.to_raster(
            out_dir / f"SST_Frequence_gt_{threshold:g}C_{int(y)}.tif",
            dtype="float32",
            nodata=np.nan,
        )

    if progress:
        progress(1.0, "Fréquence annuelle terminée.")
    return freq


def _percentiles_fractions(percentiles_pct: list[int]) -> list[float]:
    return [p / 100 for p in percentiles_pct]


def _annual_percentiles_numpy(
    arr: np.ndarray, pcts: list[int]
) -> np.ndarray:
    """Percentiles le long de l'axe 0 (time), avec masque < 2 mois valides.

    Retourne un array de shape `(len(pcts), *arr.shape[1:])`.
    Utilise `np.nanpercentile` une seule fois (pas `groupby` xarray) ; les
    warnings « All-NaN slice » sont supprimés à l'appelant.
    """
    valid = np.sum(~np.isnan(arr), axis=0)
    mask = valid >= 2
    pcts_arr = np.nanpercentile(arr, pcts, axis=0)
    # Masque les pixels avec < 2 mois valides
    pcts_arr = np.where(mask[None, ...], pcts_arr, np.nan)
    return pcts_arr.astype("float32")


def compute_annual_percentiles_sst(
    source_dir: Path,
    output_dir: Path,
    period_start,
    period_end,
    percentiles: list[int] | None = None,
    var_name_guess: str = VAR_NAME_FALLBACK,
    progress=None,
) -> xr.DataArray:
    """Percentiles annuels SST, calculés **année par année** (RAM ~200 Mo).

    `percentiles` est une liste de valeurs en % (ex. [10, 50, 90]).
    """
    pcts = list(percentiles) if percentiles else list(PERCENTILES_DEFAULT)
    fractions = [p / 100 for p in pcts]

    files = list_files_in_period(source_dir, period_start, period_end)
    if not files:
        raise RuntimeError("Aucun fichier SST_YYYY_MM.nc trouvé dans la période.")

    # Regroupe les fichiers par année calendaire
    by_year: dict[int, list[Path]] = {}
    for f in files:
        parsed = parse_filename(f.name)
        if parsed is not None:
            by_year.setdefault(parsed[0], []).append(f)
    years = sorted(by_year.keys())
    if not years:
        raise RuntimeError("Aucune année identifiable dans les fichiers.")

    out_dir = Path(output_dir) / OUT_DIR_PCT_SST
    out_dir.mkdir(parents=True, exist_ok=True)

    per_year_data: list[np.ndarray] = []
    lat_coord = lon_coord = None

    with warnings.catch_warnings():
        # nanpercentile sur un slice 100 % NaN émet un warning ; pour des
        # cartes SST, des millions de pixels-terre sont 100 % NaN — flooder
        # le log ralentit énormément.
        warnings.simplefilter("ignore", category=RuntimeWarning)

        for i, y in enumerate(years):
            if progress:
                progress(
                    i / len(years),
                    f"Année {y} ({i + 1}/{len(years)})…",
                )
            cube_y = load_stack(by_year[y], var_name_guess=var_name_guess)
            if lat_coord is None:
                lat_coord = cube_y.lat
                lon_coord = cube_y.lon
            arr = cube_y.values  # (time, lat, lon)
            pct_arr = _annual_percentiles_numpy(arr, pcts)
            per_year_data.append(pct_arr)

            # Écrit les GeoTIFFs au fil de l'eau (progrès visible côté disque)
            for k, q in enumerate(fractions):
                da_yq = xr.DataArray(
                    pct_arr[k],
                    dims=("lat", "lon"),
                    coords={"lat": lat_coord, "lon": lon_coord},
                )
                set_geotiff_spatial(da_yq).rio.to_raster(
                    out_dir / f"SST_P{int(round(q * 100)):02d}_{y}.tif",
                    dtype="float32",
                    nodata=np.nan,
                )

    if progress:
        progress(0.95, "Construction du NetCDF combiné…")
    full = np.stack(per_year_data, axis=0)  # (year, quantile, lat, lon)
    pct = xr.DataArray(
        full,
        dims=("year", "quantile", "lat", "lon"),
        coords={
            "year": years,
            "quantile": fractions,
            "lat": lat_coord,
            "lon": lon_coord,
        },
        name="sst_percentiles",
    )
    pct.attrs["long_name"] = "Annual SST percentiles"
    pct.attrs["units"] = "degree_Celsius"
    write_netcdf(pct, out_dir / "SST_Percentiles_annuels.nc")

    if progress:
        progress(1.0, "Percentiles SST terminés.")
    return pct


def compute_annual_percentiles_anomalies(
    monthly_anomalies: xr.DataArray,
    output_dir: Path,
    percentiles: list[int] | None = None,
    progress=None,
) -> xr.DataArray:
    """Percentiles annuels des anomalies SST, calculés **année par année**.

    Entrée : DataArray (time, lat, lon) déjà sur la grille cible.
    """
    pcts = list(percentiles) if percentiles else list(PERCENTILES_DEFAULT)
    fractions = [p / 100 for p in pcts]

    if "time" not in monthly_anomalies.dims:
        raise ValueError("`monthly_anomalies` doit être indexé par `time`.")

    years = sorted(
        set(monthly_anomalies.time.dt.year.values.tolist())
    )
    if not years:
        raise RuntimeError("Aucune année dans les anomalies.")

    out_dir = Path(output_dir) / OUT_DIR_PCT_ANOM
    out_dir.mkdir(parents=True, exist_ok=True)

    lat_coord = monthly_anomalies.lat
    lon_coord = monthly_anomalies.lon
    per_year_data: list[np.ndarray] = []

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", category=RuntimeWarning)
        for i, y in enumerate(years):
            if progress:
                progress(
                    i / len(years),
                    f"Année {y} ({i + 1}/{len(years)})…",
                )
            cube_y = monthly_anomalies.sel(
                time=monthly_anomalies.time.dt.year == y
            )
            arr = cube_y.values  # (time, lat, lon)
            pct_arr = _annual_percentiles_numpy(arr, pcts)
            per_year_data.append(pct_arr)

            for k, q in enumerate(fractions):
                da_yq = xr.DataArray(
                    pct_arr[k],
                    dims=("lat", "lon"),
                    coords={"lat": lat_coord, "lon": lon_coord},
                )
                set_geotiff_spatial(da_yq).rio.to_raster(
                    out_dir / f"SST_Anomaly_P{int(round(q * 100)):02d}_{y}.tif",
                    dtype="float32",
                    nodata=np.nan,
                )

    if progress:
        progress(0.95, "Construction du NetCDF combiné…")
    full = np.stack(per_year_data, axis=0)
    pct = xr.DataArray(
        full,
        dims=("year", "quantile", "lat", "lon"),
        coords={
            "year": years,
            "quantile": fractions,
            "lat": lat_coord,
            "lon": lon_coord,
        },
        name="sst_anomaly_percentiles",
    )
    pct.attrs["description"] = "Annual SST anomaly percentiles"
    pct.attrs["percentiles"] = ", ".join(f"P{p:02d}" for p in pcts)
    write_netcdf(pct, out_dir / "SST_Anomaly_Percentiles_annuels.nc")

    if progress:
        progress(1.0, "Percentiles d'anomalies terminés.")
    return pct
