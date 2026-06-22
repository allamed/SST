"""Schéma déclaratif d'un sous-onglet pédagogique.

Une `StepSpec` décrit une étape (#1 à #10) de façon déclarative ; le runner
générique `core/step_runner.py` la consomme pour rendre les 4 cartes ① ② ③ ④
et déclencher le calcul.

Les pages n'ont plus à dupliquer le pattern « inputs + méthode + bouton +
résultat » : elles importent un SPEC et délèguent au runner.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any, Callable, Literal

import xarray as xr

from core.ui_sidebar import SidebarState
from core.validation import Check

ArtifactKind = Literal["climatology", "monthly_anomalies", "annual_anomalies"]
ArtifactSource = Literal["session", "disk"]


@dataclass(frozen=True)
class ArtifactRef:
    """Référence vers un artefact scientifique amont (climato, anomalies…).

    `payload` est le DataArray déjà chargé ; `path` est `None` quand la source
    est `"session"`. `signature` sert à hasher le contexte pour invalider les
    résultats stockés en `st.session_state`.
    """

    kind: ArtifactKind
    source: ArtifactSource
    payload: xr.DataArray | None
    path: Path | None = None

    @property
    def signature(self) -> str:
        if self.source == "disk" and self.path is not None:
            try:
                return f"disk::{self.path}::{self.path.stat().st_mtime}"
            except OSError:
                return f"disk::{self.path}::?"
        # Pour une source `session`, on s'appuie sur l'identité du DataArray.
        return f"session::{id(self.payload)}"


@dataclass
class RunContext:
    """État d'entrée d'une étape pour un rerun Streamlit donné."""

    sidebar: SidebarState
    local_period: tuple[date, date]
    upstream: dict[str, ArtifactRef | None] = field(default_factory=dict)
    pedagogy_mode: bool = True

    def hash(self) -> str:
        payload = {
            "src": str(self.sidebar.source_dir),
            "start": self.local_period[0].isoformat(),
            "end": self.local_period[1].isoformat(),
            "upstream": {
                k: (None if v is None else v.signature)
                for k, v in self.upstream.items()
            },
        }
        return hashlib.sha1(
            json.dumps(payload, sort_keys=True).encode()
        ).hexdigest()[:16]


@dataclass(frozen=True)
class StepSpec:
    """Description déclarative d'un sous-onglet pédagogique."""

    step_id: str
    title: str
    method_latex: str
    method_blurb: str
    needs_upstream: tuple[ArtifactKind, ...] = ()
    canonical_artifact_dirs: dict[ArtifactKind, Path] = field(default_factory=dict)
    # Granularité du sélecteur de période local : "month" → année + mois,
    # "year" → année seule (les calculs annuels n'ont aucun sens sur des
    # bornes mi-mois). Default: "month" (cohérent avec les données mensuelles).
    period_granularity: Literal["month", "year"] = "month"

    build_checks: Callable[[RunContext], list[Check]] | None = None
    render_inputs_preview: Callable[[RunContext], None] | None = None
    render_intermediate: Callable[[RunContext], None] | None = None
    compute: Callable[[RunContext], Any] | None = None
    render_result: Callable[[Any, RunContext], None] | None = None
    # Restauration d'un résultat précédent depuis le disque (run_dir trouvé
    # via `core.persistence.find_latest_run_for`). Permet de survivre à un
    # refresh de page sans relancer le calcul.
    restore_from_disk: Callable[[Path, RunContext], Any] | None = None
    # Signature des paramètres SPEC-spécifiques (seuil, percentiles…) lus
    # depuis `st.session_state`. Concaténée au ctx_hash par le runner pour
    # invalider correctement le cache disque.
    params_signature: Callable[[], str] | None = None
