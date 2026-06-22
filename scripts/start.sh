#!/usr/bin/env bash
# Lance la plateforme SST sur http://localhost:8501 et ouvre le navigateur.
set -e
cd "$(dirname "$0")/.."

if [ ! -d ".venv" ]; then
    echo "L'environnement n'est pas installé. Lance d'abord ./scripts/setup.sh"
    exit 1
fi

# Active uv s'il est dans ~/.local/bin
if [ -f "$HOME/.local/bin/env" ]; then
    source "$HOME/.local/bin/env"
fi

# Ouvre le navigateur sur localhost après ~2 s (pendant que streamlit boot)
(sleep 2 && open "http://localhost:8501" 2>/dev/null || xdg-open "http://localhost:8501" 2>/dev/null) &

echo "▶ Lancement de la plateforme SST sur http://localhost:8501"
echo "  (Ctrl+C pour arrêter)"
echo ""
uv run streamlit run platform/app.py --browser.gatherUsageStats false
