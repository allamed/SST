"""Page 2 — Statistiques annuelles SST (notebooks #3 et #4).

Les 3 sous-onglets (moyenne, écart-type, médiane) sont délégués au runner
pédagogique. Les contenus spécifiques sont dans
`core/step_specs/s03_stats_annuelles.py` (factory partagée par les 3).
"""

from __future__ import annotations

import sys
from pathlib import Path

PLATFORM_ROOT = Path(__file__).resolve().parents[1]
if str(PLATFORM_ROOT) not in sys.path:
    sys.path.insert(0, str(PLATFORM_ROOT))

import streamlit as st  # noqa: E402

from core.step_runner import run as run_step  # noqa: E402
from core.step_specs.s03_stats_annuelles import (  # noqa: E402
    SPEC_MEAN,
    SPEC_MEDIAN,
    SPEC_STD,
)
from core.ui_sidebar import render_sidebar  # noqa: E402
from core.ui_theme import apply_theme, page_header  # noqa: E402

st.set_page_config(page_title="Statistiques annuelles", page_icon="📊", layout="wide")

apply_theme(animated_bg=False)
state = render_sidebar()

page_header(
    icon="chart",
    title="Module 2 — Statistiques annuelles",
    subtitle=(
        "Moyenne et écart-type annuels (notebook #3) et médiane annuelle "
        "(notebook #4) — calculs pixel-par-pixel sur la grille cible."
    ),
)

tab_mean, tab_std, tab_med = st.tabs(
    ["Moyenne annuelle", "Écart-type annuel", "Médiane annuelle"]
)

with tab_mean:
    run_step(SPEC_MEAN, sidebar=state)

with tab_std:
    run_step(SPEC_STD, sidebar=state)

with tab_med:
    run_step(SPEC_MEDIAN, sidebar=state)
