"""Sélecteur d'artefact amont (climato, anomalies…).

V1 : deux sources :
1. « Calculé dans la session courante » — lecture de
   `st.session_state["artifacts"][kind]`.
2. « NetCDF existant dans un dossier projet » — listage des `.nc` du dossier
   canonique (ex. `Climatologie_mensuelle/`).

L'upload d'un NetCDF personnalisé est prévu mais désactivé en V1.
"""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import streamlit as st
import xarray as xr

from core.anomalies import load_precomputed_monthly_anomalies
from core.climatology import load_precomputed_climatology
from core.step_spec import ArtifactKind, ArtifactRef

_SESSION_KEY = "artifacts"


def store_artifact(kind: ArtifactKind, payload: xr.DataArray) -> None:
    """Enregistre un artefact en session pour qu'une étape aval puisse le réutiliser."""
    bucket = st.session_state.setdefault(_SESSION_KEY, {})
    bucket[kind] = ArtifactRef(
        kind=kind, source="session", payload=payload, path=None
    )


def _list_disk_nc(canonical_dir: Path) -> list[Path]:
    if not canonical_dir.is_dir():
        return []
    return sorted(
        p for p in canonical_dir.iterdir()
        if p.is_file() and p.suffix == ".nc"
    )


def _load_disk(kind: ArtifactKind, path: Path) -> xr.DataArray:
    if kind == "climatology":
        return load_precomputed_climatology(path.parent)
    if kind == "monthly_anomalies":
        return load_precomputed_monthly_anomalies(path)
    # annual_anomalies : fallback générique
    ds = xr.open_dataset(path)
    for _, var in ds.data_vars.items():
        if "year" in var.dims:
            return var
    raise ValueError(f"Aucune variable annuelle dans {path}")


def render_artifact_picker(
    kind: ArtifactKind,
    canonical_dir: Path,
    *,
    key: str,
    label: str | None = None,
) -> ArtifactRef | None:
    """Affiche un sélecteur d'artefact amont. Retourne un `ArtifactRef` ou `None`."""
    label = label or {
        "climatology": "Climatologie de référence",
        "monthly_anomalies": "Anomalies mensuelles de référence",
        "annual_anomalies": "Anomalies annuelles de référence",
    }.get(kind, "Artefact amont")

    session_ref: ArtifactRef | None = (
        st.session_state.get(_SESSION_KEY, {}).get(kind)
    )
    disk_files = _list_disk_nc(canonical_dir)

    options: list[tuple[Literal["session", "disk", "upload"], Path | None]] = []
    if session_ref is not None:
        options.append(("session", None))
    options.extend(("disk", p) for p in disk_files)
    options.append(("upload", None))  # désactivé V1

    if not options or (len(options) == 1 and options[0][0] == "upload"):
        st.warning(
            f"**{label}** indisponible : aucun artefact en session ni dans "
            f"`{canonical_dir.name}/`. Calculez-le d'abord à l'étape amont."
        )
        return None

    def _fmt(o):
        kind_o, p = o
        if kind_o == "session":
            return "✨ Calculé dans la session courante"
        if kind_o == "disk":
            return f"📁 {p.parent.name}/{p.name}"
        return "📤 Uploader un NetCDF (bientôt)"

    choice = st.selectbox(
        label,
        options=options,
        format_func=_fmt,
        key=f"{key}:choice",
        help=(
            "« Session » réutilise l'artefact que vous venez de calculer. "
            "« Disque » charge un NetCDF déjà présent dans le dossier projet."
        ),
    )

    src, path = choice
    if src == "upload":
        st.info("L'upload d'un NetCDF personnalisé sera disponible plus tard.")
        return None
    if src == "session":
        return session_ref
    # src == "disk"
    assert path is not None
    try:
        payload = _load_disk(kind, path)
    except Exception as e:  # noqa: BLE001 — message lisible côté UI
        st.error(f"Lecture impossible de `{path.name}` : {e}")
        return None
    return ArtifactRef(kind=kind, source="disk", payload=payload, path=path)
