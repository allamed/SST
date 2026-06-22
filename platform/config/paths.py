"""Chemins par défaut et gestion des dossiers d'exécution.

Hypothèse d'arborescence (résolue dynamiquement à partir de ce fichier) :

    Projet_Changement_climatique/
    ├── CODE/
    ├── SST_1985_2025/
    ├── Climatologie_mensuelle/ ...
    └── platform/
        ├── config/paths.py   ← ce fichier
        └── outputs/

`PROJECT_ROOT` pointe sur `Projet_Changement_climatique/`, `PLATFORM_ROOT` sur
`platform/`. Cette résolution dynamique évite tout chemin Windows en dur (cf.
les notebooks d'origine).
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

PLATFORM_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = PLATFORM_ROOT.parent
DATA_ROOT = PROJECT_ROOT / "data"


def _detect(*candidates: Path) -> Path:
    """Retourne le premier candidat qui existe sur disque ; sinon le 1er
    (qui devient l'emplacement par défaut pour de futures écritures).
    """
    for c in candidates:
        if c.is_dir():
            return c
    return candidates[0]


# La plateforme accepte deux layouts pour permettre la transition :
#   1. **Nouveau (recommandé)** : tout sous `data/`, gitignored par défaut.
#   2. **Legacy** : dossiers directement à la racine du projet (config
#      d'origine, avant restructuration distribuable).
# `_detect` choisit le premier qui existe — zero migration côté utilisateur.

DEFAULT_SST_DIR = _detect(
    DATA_ROOT / "SST_1985_2025",
    PROJECT_ROOT / "SST_1985_2025",
)
DEFAULT_OUTPUTS_ROOT = PLATFORM_ROOT / "outputs"

PRECOMPUTED_DIRS = {
    "climatologie": _detect(
        DATA_ROOT / "Climatologie_mensuelle",
        PROJECT_ROOT / "Climatologie_mensuelle",
    ),
    "anomalies_mensuelles": _detect(
        DATA_ROOT / "Anomalies_mensuelles",
        PROJECT_ROOT / "Anomalies_mensuelles",
    ),
    "anomalies_annuelles": _detect(
        DATA_ROOT / "Anomalies_annuelles",
        PROJECT_ROOT / "Anomalies_annuelles",
    ),
    "moyenne_annuelle": _detect(
        DATA_ROOT / "Moyenne_annuelle",
        PROJECT_ROOT / "Moyenne_annuelle",
    ),
    "ecart_type_annuelle": _detect(
        DATA_ROOT / "Ecart_type_annuelle",
        PROJECT_ROOT / "Ecart_type_annuelle",
    ),
    "mediane_annuelle": _detect(
        DATA_ROOT / "Mediane_annuelle_SST",
        PROJECT_ROOT / "Mediane_annuelle_SST",
    ),
    "frequence_annuelle": _detect(
        DATA_ROOT / "Frequence_annuelle_SST",
        PROJECT_ROOT / "Frequence_annuelle_SST",
    ),
    "percentiles_sst": _detect(
        DATA_ROOT / "Percentiles_annuels_SST",
        PROJECT_ROOT / "Percentiles_annuels_SST",
    ),
    "percentiles_anomalies": _detect(
        DATA_ROOT / "Percentiles_annuels_Anomaly",
        PROJECT_ROOT / "Percentiles_annuels_Anomaly",
    ),
    "moyenne_mobile": _detect(
        DATA_ROOT / "Moyenne_mobile_12mois",
        PROJECT_ROOT / "Moyenne_mobile_12mois",
    ),
}


def new_run_dir(label: str | None = None) -> Path:
    """Crée et retourne un dossier de sortie horodaté unique pour un run."""
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    suffix = f"_{label}" if label else ""
    run_dir = DEFAULT_OUTPUTS_ROOT / f"run_{ts}{suffix}"
    run_dir.mkdir(parents=True, exist_ok=True)
    return run_dir
