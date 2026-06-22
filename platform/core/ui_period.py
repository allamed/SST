"""Sélecteur de période local à un sous-onglet.

Les données SST sont mensuelles → on n'expose **jamais** le jour. Deux
granularités :
- `"month"` : deux paires (année, mois) pour début et fin.
- `"year"`  : année seule, le calcul porte sur l'année calendaire entière.

Pré-rempli avec la période sidebar, surchargeable. Une checkbox « Utiliser
la période sidebar » grise les widgets — la valeur retournée suit alors
en direct la sidebar (pas une copie figée).
"""

from __future__ import annotations

from datetime import date
from typing import Literal

import streamlit as st


MOIS_FR = {
    1: "Janvier", 2: "Février", 3: "Mars", 4: "Avril",
    5: "Mai", 6: "Juin", 7: "Juillet", 8: "Août",
    9: "Septembre", 10: "Octobre", 11: "Novembre", 12: "Décembre",
}


def _round_to_year_bounds(period: tuple[date, date]) -> tuple[date, date]:
    """Étend la période aux bornes annuelles (Jan début, Déc fin)."""
    start, end = period
    return date(start.year, 1, 15), date(end.year, 12, 15)


def _clamp_to_available(
    start: date, end: date, available: tuple[date, date] | None
) -> tuple[date, date]:
    """Clamp les bornes pour ne pas dépasser la plage réelle des données.

    Indispensable pour la granularité « year » : si la dernière année n'a
    pas tous ses mois (ex. 2025 s'arrête en octobre), `end = 2025-12-15`
    déborderait et la validation `check_period_within_available` planterait.
    """
    if available is None:
        return start, end
    a_start, a_end = available
    return max(start, a_start), min(end, a_end)


def _safe_index(values: list, target, *, default: int = 0) -> int:
    try:
        return values.index(target)
    except ValueError:
        return default


def render_local_period(
    sidebar_period: tuple[date, date],
    available_period: tuple[date, date] | None,
    *,
    key: str,
    granularity: Literal["month", "year"] = "month",
) -> tuple[date, date, bool]:
    """Rend les sélecteurs de période + checkbox sidebar.

    Retourne `(start, end, use_sidebar)`. Les dates utilisent toujours le
    jour 15 (convention plateforme — milieu de mois).
    """
    if available_period is None:
        a_start, a_end = sidebar_period
    else:
        a_start, a_end = available_period

    use_sb = st.checkbox(
        "Utiliser la période sidebar",
        value=True,
        key=f"{key}:use_sidebar",
        help=(
            "Décochez pour définir une période propre à cette étape, sans "
            "toucher au reste de la session."
        ),
    )

    years = list(range(a_start.year, a_end.year + 1))
    if granularity == "year":
        c1, c2 = st.columns(2)
        with c1:
            start_year = st.selectbox(
                "Année début",
                years,
                index=_safe_index(years, sidebar_period[0].year),
                disabled=use_sb,
                key=f"{key}:start_year",
            )
        with c2:
            end_year = st.selectbox(
                "Année fin",
                years,
                index=_safe_index(years, sidebar_period[1].year, default=len(years) - 1),
                disabled=use_sb,
                key=f"{key}:end_year",
            )
        if use_sb:
            # On force des bornes annuelles complètes même en mode sidebar :
            # l'utilisateur a marqué cette étape comme « annuelle ».
            rounded = _round_to_year_bounds(sidebar_period)
            clamped = _clamp_to_available(*rounded, available_period)
            return clamped + (True,)
        clamped = _clamp_to_available(
            date(start_year, 1, 15),
            date(end_year, 12, 15),
            available_period,
        )
        return clamped + (False,)

    # granularity == "month"
    months = list(range(1, 13))
    c1, c2 = st.columns([1, 1])
    with c1:
        st.markdown("**Début**")
        cy, cm = st.columns(2)
        with cy:
            start_year = st.selectbox(
                "Année",
                years,
                index=_safe_index(years, sidebar_period[0].year),
                disabled=use_sb,
                key=f"{key}:start_year",
            )
        with cm:
            start_month = st.selectbox(
                "Mois",
                months,
                index=_safe_index(months, sidebar_period[0].month),
                format_func=lambda m: MOIS_FR[m],
                disabled=use_sb,
                key=f"{key}:start_month",
            )
    with c2:
        st.markdown("**Fin**")
        cy, cm = st.columns(2)
        with cy:
            end_year = st.selectbox(
                "Année",
                years,
                index=_safe_index(years, sidebar_period[1].year, default=len(years) - 1),
                disabled=use_sb,
                key=f"{key}:end_year",
            )
        with cm:
            end_month = st.selectbox(
                "Mois",
                months,
                index=_safe_index(months, sidebar_period[1].month, default=11),
                format_func=lambda m: MOIS_FR[m],
                disabled=use_sb,
                key=f"{key}:end_month",
            )

    if use_sb:
        return sidebar_period[0], sidebar_period[1], True
    clamped = _clamp_to_available(
        date(start_year, start_month, 15),
        date(end_year, end_month, 15),
        available_period,
    )
    return clamped + (False,)
