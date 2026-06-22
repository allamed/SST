"""Moteur de validation réactive pour les sous-onglets pédagogiques.

Chaque fonction `check_*` est pure et retourne un `Check`. Elles n'ouvrent
JAMAIS un cube SST — elles travaillent sur les noms de fichiers et les dims
d'un DataArray déjà chargé (climatologie, anomalies). Cela garantit que le
panneau de validation se recalcule sans latence à chaque rerun Streamlit.

Le rendu est dans `core/pedagogy.py` (séparation logique / UI).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Literal

import xarray as xr

from core.dates import list_files_in_period, parse_filename, scan_period

Level = Literal["error", "warning", "info"]


@dataclass(frozen=True)
class Check:
    id: str
    level: Level
    label: str
    ok: bool
    detail: str = ""


@dataclass
class ValidationReport:
    checks: list[Check] = field(default_factory=list)

    @property
    def has_error(self) -> bool:
        return any((c.level == "error") and (not c.ok) for c in self.checks)

    @property
    def has_warning(self) -> bool:
        return any((c.level == "warning") and (not c.ok) for c in self.checks)

    @property
    def ok(self) -> bool:
        return all(c.ok for c in self.checks)


def _months_between(start: date, end: date) -> int:
    """Nombre de pas mensuels inclus dans [start, end] (1 mois = 1 unité)."""
    if end < start:
        return 0
    return (end.year - start.year) * 12 + (end.month - start.month) + 1


def check_source_dir(src_dir: Path) -> Check:
    """Le dossier source existe et contient au moins 1 fichier SST_YYYY_MM.nc."""
    p = Path(src_dir)
    if not p.is_dir():
        return Check(
            id="source_dir",
            level="error",
            label="Dossier source",
            ok=False,
            detail=f"Le dossier `{p}` n'existe pas.",
        )
    scan = scan_period(p)
    if scan is None:
        return Check(
            id="source_dir",
            level="error",
            label="Dossier source",
            ok=False,
            detail=f"Aucun fichier `SST_YYYY_MM.nc` dans `{p}`.",
        )
    return Check(
        id="source_dir",
        level="error",
        label="Dossier source",
        ok=True,
        detail=f"Plage détectée : {scan[0].isoformat()} → {scan[1].isoformat()}",
    )


def check_period_bounds(start: date, end: date) -> Check:
    """`start` doit précéder ou égaler `end`."""
    if start > end:
        return Check(
            id="period_bounds",
            level="error",
            label="Bornes de la période",
            ok=False,
            detail=f"Début {start} postérieur à fin {end}.",
        )
    return Check(
        id="period_bounds",
        level="error",
        label="Bornes de la période",
        ok=True,
        detail=f"{start} → {end}",
    )


def check_period_within_available(
    start: date, end: date, available: tuple[date, date] | None
) -> Check:
    """La période demandée est incluse dans la plage détectée du dossier source."""
    if available is None:
        return Check(
            id="period_within_available",
            level="error",
            label="Période ⊆ plage disponible",
            ok=False,
            detail="Aucune plage de référence (dossier source vide ou invalide).",
        )
    a_start, a_end = available
    if start < a_start or end > a_end:
        return Check(
            id="period_within_available",
            level="error",
            label="Période ⊆ plage disponible",
            ok=False,
            detail=(
                f"Période {start}→{end} hors plage disponible "
                f"{a_start}→{a_end}."
            ),
        )
    return Check(
        id="period_within_available",
        level="error",
        label="Période ⊆ plage disponible",
        ok=True,
        detail=f"⊆ {a_start} → {a_end}",
    )


def check_monthly_gaps(src_dir: Path, start: date, end: date) -> Check:
    """Warning si moins de fichiers que de mois attendus dans la période."""
    expected = _months_between(start, end)
    if expected <= 0:
        return Check(
            id="monthly_gaps",
            level="warning",
            label="Continuité mensuelle",
            ok=True,
            detail="Période vide.",
        )
    p = Path(src_dir)
    if not p.is_dir():
        return Check(
            id="monthly_gaps",
            level="warning",
            label="Continuité mensuelle",
            ok=False,
            detail=f"Dossier source inaccessible : `{p}`.",
        )
    files = list_files_in_period(p, start, end)
    found = len(files)
    if found == expected:
        return Check(
            id="monthly_gaps",
            level="warning",
            label="Continuité mensuelle",
            ok=True,
            detail=f"{found}/{expected} mois disponibles.",
        )

    # Liste les mois manquants (max 6 affichés).
    have = set()
    for f in files:
        parsed = parse_filename(f.name)
        if parsed is not None:
            have.add(parsed)
    missing: list[tuple[int, int]] = []
    y, m = start.year, start.month
    while (y, m) <= (end.year, end.month):
        if (y, m) not in have:
            missing.append((y, m))
        m += 1
        if m == 13:
            m = 1
            y += 1
    sample = ", ".join(f"{yy}-{mm:02d}" for yy, mm in missing[:6])
    extra = "" if len(missing) <= 6 else f" (+{len(missing) - 6} autres)"
    return Check(
        id="monthly_gaps",
        level="warning",
        label="Continuité mensuelle",
        ok=False,
        detail=(
            f"{found}/{expected} mois trouvés — manquants : {sample}{extra}."
        ),
    )


def check_climatology_compat(
    clim: xr.DataArray | None, ref: xr.DataArray | None
) -> Check:
    """La climatologie a 12 mois et sa grille spatiale = grille de référence.

    `ref` est typiquement un échantillon SST (1er fichier de la période)
    déjà interpolé sur la grille cible. On compare uniquement les tailles
    et valeurs des dims lat/lon : si elles diffèrent, l'opération
    `SST(t) − Climato(month(t))` produira des NaN ou plantera.
    """
    if clim is None:
        return Check(
            id="climatology_compat",
            level="error",
            label="Climatologie",
            ok=False,
            detail="Aucune climatologie sélectionnée.",
        )
    if "month" not in clim.dims:
        return Check(
            id="climatology_compat",
            level="error",
            label="Climatologie",
            ok=False,
            detail=f"Dimension `month` absente (dims: {tuple(clim.dims)}).",
        )
    nm = int(clim.sizes["month"])
    if nm != 12:
        return Check(
            id="climatology_compat",
            level="error",
            label="Climatologie",
            ok=False,
            detail=f"Climatologie incomplète : {nm}/12 mois.",
        )
    if not {"lat", "lon"}.issubset(set(clim.dims)):
        return Check(
            id="climatology_compat",
            level="error",
            label="Climatologie",
            ok=False,
            detail=f"Dimensions spatiales manquantes (dims: {tuple(clim.dims)}).",
        )
    if ref is not None:
        cl_lat = int(clim.sizes["lat"])
        cl_lon = int(clim.sizes["lon"])
        ref_lat = int(ref.sizes.get("lat", -1))
        ref_lon = int(ref.sizes.get("lon", -1))
        if (cl_lat, cl_lon) != (ref_lat, ref_lon):
            return Check(
                id="climatology_compat",
                level="error",
                label="Climatologie",
                ok=False,
                detail=(
                    f"Grille climatologie ({cl_lat}×{cl_lon}) ≠ "
                    f"grille SST ({ref_lat}×{ref_lon})."
                ),
            )
    return Check(
        id="climatology_compat",
        level="error",
        label="Climatologie",
        ok=True,
        detail=f"12 mois · grille {int(clim.sizes['lat'])}×{int(clim.sizes['lon'])}",
    )
