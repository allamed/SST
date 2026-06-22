"""Page 1 — Climatologie mensuelle et anomalies (notebooks #1 et #2).

Les deux sous-onglets sont délégués au runner pédagogique : ① Entrées,
② Méthode, ③ Étapes intermédiaires (mode pédagogique), ④ Résultat. La
mécanique est dans `core/step_runner.py` ; les contenus spécifiques sont
décrits dans `core/step_specs/s01_climatologie.py` et
`core/step_specs/s02_anomalies_mensuelles.py`.
"""

from __future__ import annotations

import sys
from pathlib import Path

# Permet à la page d'importer `config.*` et `core.*` quand Streamlit charge la
# page directement (sans passer par app.py).
PLATFORM_ROOT = Path(__file__).resolve().parents[1]
if str(PLATFORM_ROOT) not in sys.path:
    sys.path.insert(0, str(PLATFORM_ROOT))

import streamlit as st  # noqa: E402

from core.step_runner import run as run_step  # noqa: E402
from core.step_specs.s01_climatologie import SPEC as SPEC_CLIM  # noqa: E402
from core.step_specs.s02_anomalies_mensuelles import SPEC as SPEC_ANOM  # noqa: E402
from core.ui_sidebar import render_sidebar  # noqa: E402
from core.ui_theme import apply_theme, page_header  # noqa: E402

st.set_page_config(page_title="Climatologie & anomalies", page_icon="🌡", layout="wide")

apply_theme(animated_bg=False)
state = render_sidebar()

page_header(
    icon="thermometer",
    title="Module 1 — Climatologie & anomalies",
    subtitle=(
        "Climatologie mensuelle SST (notebook #1) et anomalies mensuelles "
        "+ annuelles (notebook #2) par rapport à cette référence."
    ),
)

tab_clim, tab_anom = st.tabs(["Climatologie mensuelle", "Anomalies"])

with tab_clim:
    run_step(SPEC_CLIM, sidebar=state)

with tab_anom:
    run_step(SPEC_ANOM, sidebar=state)
