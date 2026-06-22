# Plateforme d'analyse statistique SST

Application Streamlit qui encapsule les 10 notebooks de `CODE/` en une interface unique.

## Installation

```bash
cd /Users/mohamedallam/Desktop/Projet_Changement_climatique
python3 -m venv platform/.venv          # Python 3.11+ (3.14 testé)
source platform/.venv/bin/activate
pip install -r platform/requirements.txt
```

## Lancement

```bash
streamlit run platform/app.py
```

L'app s'ouvre sur http://localhost:8501.

## Tests

```bash
cd platform && python -m pytest tests/ -v
```

## Arborescence

```
platform/
├── app.py              # Page d'accueil
├── pages/              # Pages Streamlit (1 par module métier)
├── core/               # Logique scientifique extraite des notebooks
├── config/             # Constantes (grille, percentiles, chemins par défaut)
├── outputs/            # Résultats horodatés (1 sous-dossier par run)
└── tests/              # Tests pytest + oracles
```

## Conventions

- **Sources** : NetCDF nommés `SST_YYYY_MM.nc` dans le dossier configuré (par défaut `SST_1985_2025/`).
- **Sorties** : chaque run écrit dans `platform/outputs/run_YYYYMMDD_HHMMSS_<label>/`.
- **Grille cible** : 37–20°N / -24–0°E, résolution 0.01°, EPSG:4326. Définie dans `config/defaults.py`.

## État

Voir le plan d'implémentation : `~/.claude/plans/jazzy-rolling-puffin.md`.
