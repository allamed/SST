"""Page 4 — Analyse temporelle (notebooks #8, #10, #9).

Les 3 sous-onglets sont délégués au runner pédagogique. Spécificités :
- #8 Moyenne mobile : input slider fenêtre (1–12 mois), dépend anomalies.
- #10 SST brute & tendance : mode global/point, série + tendance + carte
  pixel-wise lourde via bouton séparé dans la carte ④.
- #9 Graphe anomalies : 3 modes (global / emprise / point), dépend anomalies.
"""

from __future__ import annotations

import sys
from pathlib import Path

PLATFORM_ROOT = Path(__file__).resolve().parents[1]
if str(PLATFORM_ROOT) not in sys.path:
    sys.path.insert(0, str(PLATFORM_ROOT))

import streamlit as st  # noqa: E402

from core.step_runner import run as run_step  # noqa: E402
from core.step_specs.s08_moyenne_mobile import SPEC as SPEC_MA  # noqa: E402
from core.step_specs.s09_graphe_anomalies import SPEC as SPEC_ANOM_EVO  # noqa: E402
from core.step_specs.s10_sst_tendance import SPEC as SPEC_TREND  # noqa: E402
from core.ui_sidebar import render_sidebar  # noqa: E402
from core.ui_theme import apply_theme, page_header  # noqa: E402

st.set_page_config(page_title="Analyse temporelle", page_icon="⏱", layout="wide")

apply_theme(animated_bg=False)
state = render_sidebar()

page_header(
    icon="globe",
    title="Module 4 — Analyse temporelle",
    subtitle=(
        "Moyenne mobile des anomalies (#8), SST brute + tendance avec carte "
        "pixel-wise (#10), séries d'anomalies global/emprise/point (#9)."
    ),
)

tab_ma, tab_trend, tab_anom_evo = st.tabs(
    ["Moyenne mobile", "SST brute & tendance", "Graphe anomalies"]
)

with tab_ma:
    run_step(SPEC_MA, sidebar=state)

with tab_trend:
    run_step(SPEC_TREND, sidebar=state)

with tab_anom_evo:
    run_step(SPEC_ANOM_EVO, sidebar=state)
