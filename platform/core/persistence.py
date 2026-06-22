"""Persistance des résultats des étapes entre sessions Streamlit.

Le `session_state` Streamlit est perdu à chaque rafraîchissement de page.
Pour éviter à l'utilisateur de relancer un calcul lourd, on encode le
`ctx.hash()` dans le nom du dossier `outputs/run_…` créé par le compute, ce
qui permet de retrouver le résultat sur disque au prochain chargement de
page si l'utilisateur revient avec les mêmes inputs.

Convention du nom de dossier : `run_<TIMESTAMP>_<step_id>_h<ctx_hash>`.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from config.paths import DEFAULT_OUTPUTS_ROOT


def new_run_dir_with_hash(step_id: str, ctx_hash: str) -> Path:
    """Crée un dossier de sortie horodaté contenant le hash du contexte.

    Format : `outputs/run_<YYYYMMDD_HHMMSS>_<step_id>_h<ctx_hash>/`.
    """
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    run_dir = DEFAULT_OUTPUTS_ROOT / f"run_{ts}_{step_id}_h{ctx_hash}"
    run_dir.mkdir(parents=True, exist_ok=True)
    return run_dir


def find_latest_run_for(step_id: str, ctx_hash: str) -> Path | None:
    """Trouve le dossier de run le plus récent pour `(step_id, ctx_hash)`.

    Retourne `None` si aucun dossier ne matche.
    """
    needle = f"_{step_id}_h{ctx_hash}"
    if not DEFAULT_OUTPUTS_ROOT.is_dir():
        return None
    candidates = [
        p for p in DEFAULT_OUTPUTS_ROOT.iterdir()
        if p.is_dir() and needle in p.name
    ]
    if not candidates:
        return None
    return max(candidates, key=lambda p: p.stat().st_mtime)
