"""Tests unitaires du parsing de noms de fichiers et du scan de plage."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from core.dates import list_files_in_period, parse_filename, scan_period


def test_parse_filename_ok():
    assert parse_filename("SST_1985_01.nc") == (1985, 1)
    assert parse_filename("SST_2025_12.nc") == (2025, 12)


def test_parse_filename_rejects_invalid():
    assert parse_filename("foo.nc") is None
    assert parse_filename("SST_1985_1.nc") is None  # mois 1 chiffre
    # Note : `parse_filename` matche le préfixe ; le filtre `.aux` est appliqué
    # au niveau du scan de dossier (list_files_in_period / scan_period).


def test_scan_period_and_list(tmp_path: Path):
    # Crée quelques fichiers
    for y, m in [(1985, 1), (1985, 2), (1986, 1), (2025, 12)]:
        (tmp_path / f"SST_{y}_{m:02d}.nc").write_bytes(b"")
    (tmp_path / "irrelevant.txt").write_bytes(b"x")
    (tmp_path / "SST_1985_01.nc.aux").write_bytes(b"x")

    start, end = scan_period(tmp_path)
    assert start == date(1985, 1, 15)
    assert end == date(2025, 12, 15)

    files = list_files_in_period(tmp_path, date(1985, 1, 1), date(1986, 12, 31))
    assert [p.name for p in files] == [
        "SST_1985_01.nc",
        "SST_1985_02.nc",
        "SST_1986_01.nc",
    ]


def test_scan_period_empty(tmp_path: Path):
    assert scan_period(tmp_path) is None
    assert scan_period(tmp_path / "does_not_exist") is None
