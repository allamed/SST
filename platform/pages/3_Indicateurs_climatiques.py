"""Page 3 — Indicateurs climatiques (notebooks #5, #6, #7).

Les 3 sous-onglets sont délégués au runner pédagogique. Spécificités :
- #5 Fréquence : input seuil thermique (°C) dans la carte ①.
- #6 Percentiles SST : multiselect percentiles, mode global/pixel pour ③.
- #7 Percentiles anomalies : idem #6 + dépend des anomalies mensuelles (#2).
"""

from __future__ import annotations

import sys
from pathlib import Path

PLATFORM_ROOT = Path(__file__).resolve().parents[1]
if str(PLATFORM_ROOT) not in sys.path:
    sys.path.insert(0, str(PLATFORM_ROOT))

import streamlit as st  # noqa: E402

from core.step_runner import run as run_step  # noqa: E402
from core.step_specs.s05_frequence import SPEC as SPEC_FREQ  # noqa: E402
from core.step_specs.s06_percentiles import (  # noqa: E402
    SPEC_PCT_ANOM,
    SPEC_PCT_SST,
)
from core.ui_sidebar import render_sidebar  # noqa: E402
from core.ui_theme import apply_theme, page_header  # noqa: E402

st.set_page_config(page_title="Indicateurs climatiques", page_icon="📈", layout="wide")

apply_theme(animated_bg=False)
state = render_sidebar()

page_header(
    icon="activity",
    title="Module 3 — Indicateurs climatiques",
    subtitle=(
        "Exposition thermique et extrêmes : fréquence de dépassement "
        "d'un seuil (#5), percentiles SST (#6), percentiles d'anomalies (#7)."
    ),
)

tab_freq, tab_pct, tab_pct_anom = st.tabs(
    ["Fréquence de dépassement", "Percentiles SST", "Percentiles anomalies"]
)

with tab_freq:
    run_step(SPEC_FREQ, sidebar=state)

with tab_pct:
    run_step(SPEC_PCT_SST, sidebar=state)

with tab_pct_anom:
    run_step(SPEC_PCT_ANOM, sidebar=state)
