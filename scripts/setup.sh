#!/usr/bin/env bash
# Setup macOS / Linux : installe uv si manquant, prépare l'environnement Python
# et les dépendances, vérifie la présence des données SST.
#
# Usage :
#   ./scripts/setup.sh
#   ou double-clic sur scripts/setup.command (lien symbolique vers ce fichier)

set -e
cd "$(dirname "$0")/.."

echo "═══════════════════════════════════════════════════════════"
echo "  Plateforme SST — Setup"
echo "═══════════════════════════════════════════════════════════"
echo ""

# ─── 1. uv (installeur Python d'Astral) ────────────────────────────────────
if ! command -v uv &>/dev/null; then
    echo "[1/3] uv non détecté → installation…"
    curl -LsSf https://astral.sh/uv/install.sh | sh
    # Active uv dans le shell courant (PATH ~/.local/bin)
    if [ -f "$HOME/.local/bin/env" ]; then
        source "$HOME/.local/bin/env"
    else
        export PATH="$HOME/.local/bin:$PATH"
    fi
    echo "      ✓ uv installé."
else
    echo "[1/3] uv déjà installé ($(uv --version))."
fi

# ─── 2. Environnement virtuel + dépendances ────────────────────────────────
echo ""
echo "[2/3] Synchronisation de l'environnement Python…"
echo "      (peut prendre 2-5 min au premier lancement, ~10 s ensuite)"
uv sync --quiet

# ─── 3. Vérification du dossier de données ─────────────────────────────────
echo ""
DATA_NEW="data/SST_1985_2025"
DATA_OLD="SST_1985_2025"
if [ -d "$DATA_NEW" ] && [ -n "$(ls -A "$DATA_NEW" 2>/dev/null)" ]; then
    N=$(ls "$DATA_NEW"/SST_*.nc 2>/dev/null | wc -l | tr -d ' ')
    echo "[3/3] ✓ Données détectées dans $DATA_NEW/ ($N fichiers NetCDF)."
elif [ -d "$DATA_OLD" ] && [ -n "$(ls -A "$DATA_OLD" 2>/dev/null)" ]; then
    N=$(ls "$DATA_OLD"/SST_*.nc 2>/dev/null | wc -l | tr -d ' ')
    echo "[3/3] ✓ Données détectées dans $DATA_OLD/ (legacy) ($N fichiers)."
else
    echo "[3/3] ⚠ Aucune donnée SST détectée."
    echo ""
    echo "    Copie tes fichiers NetCDF (SST_YYYY_MM.nc) dans :"
    echo "       $(pwd)/data/SST_1985_2025/"
    echo ""
    echo "    Tu peux quand même lancer l'app, mais aucun calcul ne marchera"
    echo "    avant que les données soient présentes."
fi

echo ""
echo "═══════════════════════════════════════════════════════════"
echo "  ✓ Setup terminé."
echo "  Lance l'app : ./scripts/start.sh  (ou double-clic dessus)"
echo "═══════════════════════════════════════════════════════════"
