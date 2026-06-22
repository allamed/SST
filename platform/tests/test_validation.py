"""Tests unitaires du moteur de validation réactive."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import numpy as np
import xarray as xr

from core.validation import (
    ValidationReport,
    check_climatology_compat,
    check_monthly_gaps,
    check_period_bounds,
    check_period_within_available,
    check_source_dir,
)


def _touch_sst_files(dir_path: Path, months: list[tuple[int, int]]) -> None:
    for y, m in months:
        (dir_path / f"SST_{y}_{m:02d}.nc").write_bytes(b"")


# ─── check_source_dir ────────────────────────────────────────────────────────

def test_check_source_dir_missing(tmp_path: Path):
    c = check_source_dir(tmp_path / "ne_existe_pas")
    assert not c.ok and c.level == "error"


def test_check_source_dir_empty(tmp_path: Path):
    c = check_source_dir(tmp_path)
    assert not c.ok and c.level == "error"


def test_check_source_dir_ok(tmp_path: Path):
    _touch_sst_files(tmp_path, [(1990, 1), (1990, 2)])
    c = check_source_dir(tmp_path)
    assert c.ok and c.level == "error"


# ─── check_period_bounds ─────────────────────────────────────────────────────

def test_check_period_bounds_start_after_end():
    c = check_period_bounds(date(2010, 6, 15), date(2010, 1, 15))
    assert not c.ok and c.level == "error"


def test_check_period_bounds_ok():
    c = check_period_bounds(date(2010, 1, 15), date(2010, 6, 15))
    assert c.ok


# ─── check_period_within_available ───────────────────────────────────────────

def test_check_period_within_available_none():
    c = check_period_within_available(
        date(2010, 1, 15), date(2010, 6, 15), None
    )
    assert not c.ok


def test_check_period_within_available_out_of_range():
    available = (date(1985, 1, 15), date(2010, 12, 15))
    c = check_period_within_available(
        date(1980, 1, 15), date(1990, 12, 15), available
    )
    assert not c.ok and c.level == "error"


def test_check_period_within_available_ok():
    available = (date(1985, 1, 15), date(2025, 12, 15))
    c = check_period_within_available(
        date(2000, 1, 15), date(2010, 12, 15), available
    )
    assert c.ok


# ─── check_monthly_gaps ──────────────────────────────────────────────────────

def test_check_monthly_gaps_complete(tmp_path: Path):
    _touch_sst_files(tmp_path, [(2000, m) for m in range(1, 13)])
    c = check_monthly_gaps(tmp_path, date(2000, 1, 1), date(2000, 12, 31))
    assert c.ok and c.level == "warning"


def test_check_monthly_gaps_with_holes(tmp_path: Path):
    _touch_sst_files(tmp_path, [(2000, m) for m in [1, 2, 3, 5, 6, 7, 9]])
    c = check_monthly_gaps(tmp_path, date(2000, 1, 1), date(2000, 12, 31))
    assert not c.ok and c.level == "warning"
    # Doit mentionner au moins un mois manquant (avril, août, …)
    assert "2000-04" in c.detail or "2000-08" in c.detail


# ─── check_climatology_compat ────────────────────────────────────────────────

def _fake_clim(months: int = 12, lat: int = 100, lon: int = 100) -> xr.DataArray:
    return xr.DataArray(
        np.zeros((months, lat, lon), dtype="float32"),
        dims=("month", "lat", "lon"),
        coords={
            "month": np.arange(1, months + 1),
            "lat": np.linspace(20, 37, lat),
            "lon": np.linspace(-24, 0, lon),
        },
    )


def _fake_ref(lat: int = 100, lon: int = 100) -> xr.DataArray:
    return xr.DataArray(
        np.zeros((lat, lon), dtype="float32"),
        dims=("lat", "lon"),
        coords={
            "lat": np.linspace(20, 37, lat),
            "lon": np.linspace(-24, 0, lon),
        },
    )


def test_check_climatology_none():
    c = check_climatology_compat(None, _fake_ref())
    assert not c.ok and c.level == "error"


def test_check_climatology_incomplete():
    c = check_climatology_compat(_fake_clim(months=11), _fake_ref())
    assert not c.ok and "11/12" in c.detail


def test_check_climatology_grid_mismatch():
    c = check_climatology_compat(_fake_clim(lat=100, lon=100), _fake_ref(lat=50, lon=100))
    assert not c.ok and "Grille" in c.detail


def test_check_climatology_ok():
    c = check_climatology_compat(_fake_clim(), _fake_ref())
    assert c.ok


def test_check_climatology_ok_without_ref():
    c = check_climatology_compat(_fake_clim(), None)
    assert c.ok


# ─── ValidationReport ────────────────────────────────────────────────────────

def test_report_has_error_and_warning():
    report = ValidationReport([
        check_period_bounds(date(2010, 1, 1), date(2010, 1, 1)),  # ok error
        check_monthly_gaps(Path("/tmp/_pas_de_dir_pour_test"), date(2010, 1, 1), date(2010, 1, 1)),
    ])
    # has_error doit prendre en compte seulement les erreurs failed
    assert isinstance(report.has_error, bool)
    assert isinstance(report.has_warning, bool)
