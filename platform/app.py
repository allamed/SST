"""Page d'accueil de la plateforme d'analyse statistique SST."""

from __future__ import annotations

import sys
from pathlib import Path

# Permet aux pages `pages/*.py` d'importer `config.*` et `core.*` directement.
sys.path.insert(0, str(Path(__file__).resolve().parent))

import streamlit as st  # noqa: E402

from config.paths import PRECOMPUTED_DIRS, PROJECT_ROOT  # noqa: E402
from core.ui_sidebar import render_sidebar  # noqa: E402
from core.ui_theme import (  # noqa: E402
    apply_theme,
    footer,
    hero,
    kpi_grid,
    module_cards,
    status_grid,
)

st.set_page_config(
    page_title="Plateforme SST · Atlantique Nord",
    page_icon="🌊",
    layout="wide",
    initial_sidebar_state="expanded",
)

apply_theme()
state = render_sidebar()

# ─── Hero ─────────────────────────────────────────────────────────────
hero(
    eyebrow="Océanographie · Changement climatique",
    title="Plateforme d'analyse statistique SST",
    subtitle=(
        "Cartographie et analyse des effets du changement climatique sur le "
        "réchauffement des Océans et l'élévation du niveau de la mer"
    ),
)

# ─── KPI globaux ──────────────────────────────────────────────────────
period_label = (
    f"{state.available_period[0].year}–{state.available_period[1].year}"
    if state.available_period
    else "n/a"
)
years_span = (
    state.available_period[1].year - state.available_period[0].year + 1
    if state.available_period
    else 0
)
available = sum(1 for p in PRECOMPUTED_DIRS.values() if p.is_dir())
total = len(PRECOMPUTED_DIRS)

kpi_grid(
    [
        {
            "label": "Couverture temporelle",
            "value": period_label,
            "hint": f"{years_span} années de données mensuelles",
            "icon": "calendar",
        },
        {
            "label": "Variable suivie",
            "value": state.variable,
            "hint": "SSH / Chlorophylle en préparation",
            "icon": "thermometer",
        },
        {
            "label": "Modules disponibles",
            "value": "4",
            "hint": "10 traitements scientifiques",
            "icon": "layers",
        },
        {
            "label": "Sorties pré-calculées",
            "value": f"{available}/{total}",
            "hint": "Dossiers détectés au niveau projet",
            "icon": "database",
        },
    ]
)

# ─── Modules ──────────────────────────────────────────────────────────
st.markdown("### Modules d'analyse")
st.caption("Utilisez le menu de gauche pour naviguer dans chaque module.")

module_cards(
    [
        {
            "icon": "thermometer",
            "title": "Climatologie & anomalies",
            "desc": "Climatologie mensuelle (référence 12 mois) et anomalies "
                    "mensuelles + annuelles par rapport à cette référence.",
            "tag": "Notebooks #1, #2",
        },
        {
            "icon": "chart",
            "title": "Statistiques annuelles",
            "desc": "Moyenne, écart-type et médiane annuelles à la résolution "
                    "du pixel, sur la fenêtre temporelle choisie.",
            "tag": "Notebooks #3, #4",
        },
        {
            "icon": "activity",
            "title": "Indicateurs climatiques",
            "desc": "Fréquence de dépassement d'un seuil, percentiles SST et "
                    "percentiles d'anomalies — pour caractériser les extrêmes.",
            "tag": "Notebooks #5, #6, #7",
        },
        {
            "icon": "globe",
            "title": "Analyse temporelle",
            "desc": "Moyenne mobile 12 mois, tendance SST brute et séries "
                    "d'anomalies (global, emprise, point).",
            "tag": "Notebooks #8, #9, #10",
        },
    ]
)

# ─── Statut des sorties pré-calculées ────────────────────────────────
st.markdown("### État des dossiers de résultats")
st.caption(
    f"Lecture directe depuis `{PROJECT_ROOT.name}/` — chaque dossier présent "
    "permet à la plateforme d'éviter un recalcul complet."
)

status_grid(
    [
        {
            "name": label,
            "ok": path.is_dir(),
            "count": (sum(1 for _ in path.iterdir()) if path.is_dir() else 0),
        }
        for label, path in PRECOMPUTED_DIRS.items()
    ]
)

# ─── Contexte détaillé (pliable) ─────────────────────────────────────
with st.expander("Contexte de session"):
    st.json(
        {
            "variable": state.variable,
            "source_dir": str(state.source_dir),
            "output_dir": str(state.output_dir),
            "période": [d.isoformat() for d in state.period],
            "période_disponible": (
                [d.isoformat() for d in state.available_period]
                if state.available_period
                else None
            ),
            "utiliser_précalculé": state.use_precomputed,
        }
    )

footer(extra=f"v0.1 · {state.variable}")
