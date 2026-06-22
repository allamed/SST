"""Constantes scientifiques et valeurs UI par défaut.

Origine : extraites des notebooks `CODE/` (8 copies de la grille cible et du CRS
dans #1–#8). Centralisées ici pour qu'un éventuel changement (ex. nouvelle
emprise, autre résolution) se fasse en un seul endroit.
"""

from __future__ import annotations

import numpy as np
import xarray as xr

CRS_CIBLE = "EPSG:4326"

LAT_MIN, LAT_MAX = 20.0, 37.0
LON_MIN, LON_MAX = -24.0, 0.0
RES = 0.01

LAT_T = xr.DataArray(
    np.arange(LAT_MAX, LAT_MIN - 1e-9, -RES),
    dims="lat",
)
LON_T = xr.DataArray(
    np.arange(LON_MIN, LON_MAX + 1e-9, RES),
    dims="lon",
)

REGEX_SST_FILENAME = r"SST_(\d{4})_(\d{2})\.nc"
NETCDF_ENGINE = "netcdf4"
VAR_NAME_FALLBACK = "Band1"

SEUIL_THERMIQUE_DEFAULT = 19.0
PERCENTILES_DEFAULT = [10, 50, 90]
FENETRE_MOBILE_DEFAULT = 12
FENETRE_MOBILE_MIN = 1
FENETRE_MOBILE_MAX = 12

VARIABLES_DISPONIBLES = ["SST"]
