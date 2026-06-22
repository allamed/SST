"""Helpers de téléchargement (bytes) pour st.download_button."""

from __future__ import annotations

import io
import tempfile
from pathlib import Path

import numpy as np
import xarray as xr

from config.defaults import NETCDF_ENGINE
from core.grid import set_geotiff_spatial


def fig_to_png_bytes(fig) -> bytes:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=200, bbox_inches="tight")
    return buf.getvalue()


def fig_to_pdf_bytes(fig) -> bytes:
    buf = io.BytesIO()
    fig.savefig(buf, format="pdf", bbox_inches="tight")
    return buf.getvalue()


def dataarray_to_netcdf_bytes(da: xr.DataArray) -> bytes:
    """Sérialise un DataArray en NetCDF (in-memory via fichier temporaire)."""
    with tempfile.NamedTemporaryFile(suffix=".nc", delete=False) as tmp:
        path = Path(tmp.name)
    try:
        da.to_netcdf(path, engine=NETCDF_ENGINE)
        return path.read_bytes()
    finally:
        path.unlink(missing_ok=True)


def dataarray_to_geotiff_bytes(da: xr.DataArray) -> bytes:
    with tempfile.NamedTemporaryFile(suffix=".tif", delete=False) as tmp:
        path = Path(tmp.name)
    try:
        set_geotiff_spatial(da).rio.to_raster(path, dtype="float32", nodata=np.nan)
        return path.read_bytes()
    finally:
        path.unlink(missing_ok=True)
