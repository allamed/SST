# Plateforme d'analyse statistique SST

Cartographie et analyse des effets du changement climatique sur le
réchauffement des océans et l'élévation du niveau de la mer — focus
Atlantique Nord & littoral marocain.

## Quoi

Application web pédagogique (Streamlit) qui encapsule **10 traitements
scientifiques** sur les NetCDFs mensuels de Température de Surface de la
Mer (SST) :

| Module | Étapes |
|---|---|
| Climatologie & anomalies | climatologie mensuelle, anomalies mensuelles + annuelles |
| Statistiques annuelles | moyenne, écart-type, médiane par année |
| Indicateurs climatiques | fréquence de dépassement d'un seuil, percentiles SST et d'anomalies |
| Analyse temporelle | moyenne mobile, SST brute + tendance, séries d'anomalies (global / emprise / point) |

Chaque étape est présentée en **4 cartes pédagogiques** : ① Entrées · ②
Méthode · ③ Étapes intermédiaires · ④ Résultat.

## Installation rapide

**Prérequis** : un Mac, un PC Windows ou Linux. Aucune installation Python
préalable n'est nécessaire — le script s'en charge.

```bash
# macOS / Linux
./scripts/setup.sh

# Windows
scripts\setup.bat
```

Le script :
1. Installe **uv** (gestionnaire Python d'Astral) s'il n'est pas présent
2. Télécharge Python 3.11 si nécessaire
3. Crée un environnement virtuel `.venv/` et installe les dépendances
4. Vérifie la présence des données SST dans `data/`

**Temps** : 2-5 min au premier lancement (téléchargement deps), < 10 s ensuite.

## Lancement

```bash
# macOS / Linux
./scripts/start.sh

# Windows
scripts\start.bat
```

L'app s'ouvre automatiquement dans le navigateur sur http://localhost:8501.

## Structure du repo

```
Projet_Climat/
├── platform/             # code de la plateforme (Streamlit + modules core/)
├── data/                 # données SST (hors git, cf. data/README.md)
├── scripts/              # setup et start cross-platform
├── pyproject.toml        # dépendances
├── README.md             # ce fichier
└── INSTALL.md            # guide d'installation détaillé pour non-tech
```

Voir [`INSTALL.md`](INSTALL.md) pour le guide pas-à-pas illustré (utile
pour distribuer à des étudiants sans expérience CLI).

## Données

Les ~490 fichiers NetCDF SST (1985-2025) ne sont **pas** dans ce dépôt
(volume de plusieurs Go). Ils sont distribués séparément :
- via clé USB ou partage réseau interne pour les sessions encadrées,
- à placer dans `data/SST_1985_2025/`.

Détails dans [`data/README.md`](data/README.md).

## Développement

```bash
# Tests
uv run pytest platform/tests/ -v

# Mise à jour des dépendances
uv sync --upgrade
```

## Crédits

CRTS (Centre Royal de Télédétection Spatiale) — projet pédagogique.
