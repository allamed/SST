"""Sidebar commun à toutes les pages.

Exposé en un seul appel `render_sidebar()` qui :
- propose le sélecteur de variable (prêt pour SSH/chlorophylle, voir
  `config.defaults.VARIABLES_DISPONIBLES`) ;
- propose les dossiers source / sortie ;
- détecte automatiquement la plage temporelle disponible (`scan_period`) puis
  laisse l'utilisateur choisir « Toute la période » ou des bornes ;
- propose le toggle « Utiliser sorties pré-calculées si disponibles ».

Retourne un `SidebarState` que les pages consomment.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path

import streamlit as st

from config.defaults import VARIABLES_DISPONIBLES
from config.paths import DEFAULT_OUTPUTS_ROOT, DEFAULT_SST_DIR
from core.dates import scan_period
from core.ui_period import MOIS_FR
from core.ui_theme import render_sidebar_brand


@dataclass
class SidebarState:
    variable: str
    source_dir: Path
    output_dir: Path
    period: tuple[date, date]
    use_precomputed: bool
    available_period: tuple[date, date] | None


def render_sidebar() -> SidebarState:
    with st.sidebar:
        render_sidebar_brand()

        st.markdown("##### Variable")
        variable = st.radio(
            "Variable",
            options=VARIABLES_DISPONIBLES,
            index=0,
            help="Variable climatique à analyser. SSH, chlorophylle, etc. à venir.",
            label_visibility="collapsed",
        )

        st.markdown("##### Données")
        source_dir = Path(
            st.text_input(
                "Dossier source (NetCDF mensuels)",
                value=str(DEFAULT_SST_DIR),
                help="Dossier contenant les fichiers SST_YYYY_MM.nc.",
            )
        )

        output_dir = Path(
            st.text_input(
                "Dossier de sortie",
                value=str(DEFAULT_OUTPUTS_ROOT),
                help="Les résultats seront écrits dans un sous-dossier horodaté.",
            )
        )

        available = scan_period(source_dir)
        if available is None:
            st.warning(
                "Aucun fichier `SST_YYYY_MM.nc` détecté. Vérifiez le chemin."
            )
            today = date.today()
            available = (date(today.year, 1, 15), today)

        st.caption(
            f"Plage détectée : **{available[0].isoformat()}** → **{available[1].isoformat()}**"
        )

        st.markdown("##### Période d'analyse")
        choix = st.radio(
            "Période d'analyse",
            options=["Toute la période disponible", "Bornes personnalisées"],
            index=0,
            label_visibility="collapsed",
        )
        if choix == "Toute la période disponible":
            period = available
        else:
            years = list(range(available[0].year, available[1].year + 1))
            months = list(range(1, 13))

            st.markdown("**Début**")
            cy1, cm1 = st.columns(2)
            with cy1:
                start_year = st.selectbox(
                    "Année",
                    years,
                    index=0,
                    key="sb_start_year",
                )
            with cm1:
                start_month = st.selectbox(
                    "Mois",
                    months,
                    index=available[0].month - 1,
                    format_func=lambda m: MOIS_FR[m],
                    key="sb_start_month",
                )

            st.markdown("**Fin**")
            cy2, cm2 = st.columns(2)
            with cy2:
                end_year = st.selectbox(
                    "Année",
                    years,
                    index=len(years) - 1,
                    key="sb_end_year",
                )
            with cm2:
                end_month = st.selectbox(
                    "Mois",
                    months,
                    index=available[1].month - 1,
                    format_func=lambda m: MOIS_FR[m],
                    key="sb_end_month",
                )

            start = date(start_year, start_month, 15)
            end = date(end_year, end_month, 15)
            if start > end:
                st.error("La date de début doit précéder la date de fin.")
                period = available
            else:
                period = (start, end)

        st.markdown("##### Exécution")
        use_precomputed = st.toggle(
            "Réutiliser les sorties pré-calculées",
            value=True,
            help=(
                "Si les dossiers de résultats existent déjà au niveau du projet, "
                "la plateforme les chargera plutôt que de tout recalculer."
            ),
        )
        st.toggle(
            "Mode pédagogique",
            value=True,
            key="pedagogy_mode",
            help=(
                "Affiche la formule, l'aperçu des fichiers en entrée et les "
                "étapes intermédiaires de chaque calcul. À désactiver pour un "
                "usage expert / rapide."
            ),
        )

    return SidebarState(
        variable=variable,
        source_dir=source_dir,
        output_dir=output_dir,
        period=period,
        use_precomputed=use_precomputed,
        available_period=available,
    )
