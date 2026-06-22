# Dossier `data/`

Ce dossier accueille les données scientifiques nécessaires à la plateforme.
Il est volontairement **exclu de git** (cf. `.gitignore` à la racine) — les
NetCDFs SST font plusieurs Go et sont distribués séparément (clé USB,
partage réseau interne, ou téléchargement institutionnel).

## Structure attendue

```
data/
├── SST_1985_2025/                  # OBLIGATOIRE : NetCDFs sources
│   ├── SST_1985_01.nc
│   ├── SST_1985_02.nc
│   └── … (490 fichiers, ~5 Go)
└── Climatologie_mensuelle/         # OPTIONNEL : sorties pré-calculées
    └── SST_Climatologie_mensuelle.nc
```

Les sorties pré-calculées (`Climatologie_mensuelle/`, `Anomalies_mensuelles/`,
etc.) **ne sont pas indispensables** — la plateforme peut tout recalculer à
partir des seules SST sources. Mais les fournir économise les premiers calculs
lourds (les Anomalies pèsent ~16 Go par exemple).

## Comment placer les données

### Option 1 — Copie depuis une clé USB ou un partage

Glisse-dépose le dossier `SST_1985_2025/` directement dans `data/`. La
plateforme le détecte automatiquement au premier lancement.

### Option 2 — Layout legacy (rétro-compat)

Si tu as déjà les données à la **racine** du projet (ex.
`Projet_Changement_climatique/SST_1985_2025/`), la plateforme les détecte aussi.
Aucune migration nécessaire.

## Vérification

Après avoir placé les données, lance :

```bash
./scripts/setup.sh   # macOS/Linux
scripts\setup.bat    # Windows
```

Le script confirme la détection : `Données détectées dans data/SST_1985_2025/`.
