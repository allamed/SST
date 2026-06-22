"""Extraction de séries temporelles sur géométries — notebook #9 (3 modes).

- Mode global : moyenne spatiale sur tout le cube.
- Mode emprise : masque par GeoDataFrame (polygone(s)).
- Mode point : extraction au plus proche pixel pour (lat, lon).

L'entrée peut être :
- Un DataArray (time, lat, lon) déjà en mémoire.
- Un dossier de GeoTIFF mensuels (cas du notebook d'origine).
"""

from __future__ import annotations

import re
import tempfile
from datetime import datetime
from pathlib import Path

import geopandas as gpd
import numpy as np
import rasterio
import rasterio.mask
import xarray as xr
from shapely.geometry import shape

from config.defaults import CRS_CIBLE
from core.grid import set_geotiff_spatial


def extract_global_mean(cube: xr.DataArray) -> tuple[np.ndarray, np.ndarray]:
    series = cube.mean(dim=("lat", "lon"), skipna=True)
    return series.time.values, series.values.astype("float64")


def extract_polygon_mean(
    cube: xr.DataArray, gdf: gpd.GeoDataFrame
) -> tuple[np.ndarray, np.ndarray]:
    """Moyenne spatiale du cube masqué par les géométries du GeoDataFrame.

    Les géométries doivent être en EPSG:4326 (sinon reprojetées).
    """
    if gdf.crs is None:
        gdf = gdf.set_crs(CRS_CIBLE)
    elif str(gdf.crs).upper() != CRS_CIBLE:
        gdf = gdf.to_crs(CRS_CIBLE)

    cube_geo = set_geotiff_spatial(cube)
    clipped = cube_geo.rio.clip(gdf.geometry, gdf.crs, drop=True, invert=False)
    series = clipped.mean(dim=("lat", "lon"), skipna=True)
    return series.time.values, series.values.astype("float64")


def extract_point_series(
    cube: xr.DataArray, lat: float, lon: float
) -> tuple[np.ndarray, np.ndarray]:
    series = cube.sel(lat=lat, lon=lon, method="nearest")
    return series.time.values, series.values.astype("float64")


def load_geotiff_folder_as_cube(
    folder: Path,
    filename_pattern: str = r"(\d{4})_(\d{2})",
) -> xr.DataArray:
    """Charge un dossier de GeoTIFF mensuels en cube xarray (time, lat, lon).

    Conserve la convention du notebook : regex `YYYY_MM` dans le nom, time =
    jour 15 du mois.
    """
    folder = Path(folder)
    rx = re.compile(filename_pattern)
    layers = []
    for f in sorted(folder.iterdir()):
        if not f.name.lower().endswith(".tif"):
            continue
        m = rx.search(f.name)
        if not m:
            continue
        year, month = int(m.group(1)), int(m.group(2))
        time_val = np.datetime64(datetime(year, month, 15), "ns")
        with rasterio.open(f) as src:
            arr = src.read(1).astype("float32")
            if src.nodata is not None:
                arr[arr == src.nodata] = np.nan
            lon = np.linspace(
                src.bounds.left + src.res[0] / 2,
                src.bounds.right - src.res[0] / 2,
                src.width,
            )
            lat = np.linspace(
                src.bounds.top - src.res[1] / 2,
                src.bounds.bottom + src.res[1] / 2,
                src.height,
            )
        da = xr.DataArray(
            arr, dims=("lat", "lon"), coords={"lat": lat, "lon": lon}
        ).expand_dims(time=[time_val])
        layers.append(da)
    if not layers:
        raise RuntimeError(f"Aucun GeoTIFF mensuel exploitable dans {folder}")
    return xr.concat(layers, dim="time")


def geojson_to_gdf(geojson_obj: dict) -> gpd.GeoDataFrame:
    """Convertit un dict GeoJSON (issu de folium.Draw) en GeoDataFrame EPSG:4326."""
    if "geometry" in geojson_obj:
        geom = shape(geojson_obj["geometry"])
    else:
        geom = shape(geojson_obj)
    return gpd.GeoDataFrame({"id": [0]}, geometry=[geom], crs=CRS_CIBLE)


def shapefile_upload_to_gdf(uploaded_files) -> gpd.GeoDataFrame:
    """Charge un Shapefile uploadé (bundle .shp/.shx/.dbf/.prj…) en GeoDataFrame.

    `uploaded_files` est une liste de `UploadedFile` de Streamlit. Le bundle est
    écrit dans un répertoire temporaire avant lecture par GeoPandas.

    Si l'utilisateur a oublié le `.shx`, on demande à GDAL de le régénérer
    automatiquement à partir du `.shp` (`SHAPE_RESTORE_SHX=YES`) — c'est le
    cas typique d'un Shapefile fourni sans tous ses sidecars.
    """
    import os

    if not uploaded_files:
        raise ValueError("Aucun fichier fourni.")
    tmp = tempfile.mkdtemp(prefix="shp_upload_")
    shp_path: Path | None = None
    seen_suffixes: set[str] = set()
    for uf in uploaded_files:
        target = Path(tmp) / uf.name
        target.write_bytes(uf.getbuffer())
        seen_suffixes.add(target.suffix.lower())
        if target.suffix.lower() == ".shp":
            shp_path = target
    if shp_path is None:
        raise ValueError("Aucun fichier `.shp` détecté dans le bundle.")

    # Active la régénération auto du .shx s'il n'est pas dans le bundle.
    prev = os.environ.get("SHAPE_RESTORE_SHX")
    os.environ["SHAPE_RESTORE_SHX"] = "YES"
    try:
        gdf = gpd.read_file(shp_path)
    finally:
        if prev is None:
            os.environ.pop("SHAPE_RESTORE_SHX", None)
        else:
            os.environ["SHAPE_RESTORE_SHX"] = prev
    if gdf.crs is None:
        gdf = gdf.set_crs(CRS_CIBLE)
    elif str(gdf.crs).upper() != CRS_CIBLE:
        gdf = gdf.to_crs(CRS_CIBLE)
    return gdf
