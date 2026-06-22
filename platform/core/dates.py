"""Parsing des noms de fichiers SST et scan de la plage temporelle disponible."""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path

from config.defaults import REGEX_SST_FILENAME

_RX = re.compile(REGEX_SST_FILENAME)


def parse_filename(name: str) -> tuple[int, int] | None:
    """Retourne (year, month) si le nom matche `SST_YYYY_MM.nc`, sinon None."""
    m = _RX.match(name)
    if not m:
        return None
    return int(m.group(1)), int(m.group(2))


def scan_period(src_dir: Path) -> tuple[date, date] | None:
    """Plage (min, max) effectivement présente dans src_dir.

    Retourne None si aucun fichier `SST_YYYY_MM.nc` n'est trouvé.
    """
    src_dir = Path(src_dir)
    if not src_dir.is_dir():
        return None
    months: list[date] = []
    for f in src_dir.iterdir():
        if not f.name.endswith(".nc") or f.name.endswith(".nc.aux"):
            continue
        parsed = parse_filename(f.name)
        if parsed is None:
            continue
        y, m = parsed
        months.append(date(y, m, 15))
    if not months:
        return None
    return min(months), max(months)


def list_files_in_period(
    src_dir: Path, start: date, end: date
) -> list[Path]:
    """Liste triée des `SST_YYYY_MM.nc` dans [start, end]."""
    src_dir = Path(src_dir)
    out: list[tuple[date, Path]] = []
    for f in src_dir.iterdir():
        if not f.name.endswith(".nc") or f.name.endswith(".nc.aux"):
            continue
        parsed = parse_filename(f.name)
        if parsed is None:
            continue
        y, m = parsed
        d = date(y, m, 15)
        if start <= d <= end:
            out.append((d, f))
    out.sort(key=lambda t: t[0])
    return [p for _, p in out]
