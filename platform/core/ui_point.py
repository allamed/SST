"""Sélecteur de point géographique combinant carte interactive folium et
saisie numérique lat/lon.

Pattern : la carte est en haut, les deux `st.number_input` en dessous restent
toujours éditables. Un clic sur la carte met à jour les inputs ; saisir les
inputs ne déplace pas le marker (sera repositionné au prochain clic).
"""

from __future__ import annotations

import folium
import streamlit as st
from streamlit_folium import st_folium


# Tuiles Esri World Imagery — satellite/terrain sans frontières politiques.
# Évite la cartographie ONU/OSM par défaut qui affiche la RASD sur le
# territoire saharien. Libre d'usage, sans clé API.
_ESRI_IMAGERY = (
    "https://server.arcgisonline.com/ArcGIS/rest/services/"
    "World_Imagery/MapServer/tile/{z}/{y}/{x}"
)
_ESRI_ATTR = (
    "Tiles &copy; Esri — Sources: Esri, Maxar, Earthstar Geographics, "
    "and the GIS User Community"
)


def make_basemap(location, zoom_start: int = 5) -> folium.Map:
    """Construit une `folium.Map` avec fond Esri World Imagery (satellite).

    Fond neutre côté frontières : pas de tracé politique sur les océans et
    territoires, contrairement à OpenStreetMap qui suit la cartographie ONU.
    À utiliser partout dans la plateforme à la place d'un `folium.Map()` nu.
    """
    m = folium.Map(location=location, zoom_start=zoom_start, tiles=None)
    folium.TileLayer(
        tiles=_ESRI_IMAGERY,
        attr=_ESRI_ATTR,
        name="Esri World Imagery",
        max_zoom=18,
    ).add_to(m)
    return m


def render_point_picker(
    *,
    lat_min: float,
    lat_max: float,
    lon_min: float,
    lon_max: float,
    key: str,
    map_height: int = 320,
) -> tuple[float, float]:
    """Affiche carte folium + deux number_inputs. Retourne `(lat, lon)`."""
    lat_key = f"{key}:lat"
    lon_key = f"{key}:lon"
    last_click_key = f"{key}:last_click"

    if lat_key not in st.session_state:
        st.session_state[lat_key] = (lat_min + lat_max) / 2
    if lon_key not in st.session_state:
        st.session_state[lon_key] = (lon_min + lon_max) / 2

    # ─── Carte folium ───────────────────────────────────────────────────
    m = make_basemap(
        location=[st.session_state[lat_key], st.session_state[lon_key]],
        zoom_start=5,
    )
    folium.Rectangle(
        bounds=[[lat_min, lon_min], [lat_max, lon_max]],
        color="#0EA5E9",
        weight=1,
        fill=False,
        tooltip="Emprise des données",
    ).add_to(m)
    folium.CircleMarker(
        location=[st.session_state[lat_key], st.session_state[lon_key]],
        radius=8,
        color="#DC2626",
        weight=2,
        fill=True,
        fill_opacity=0.7,
        tooltip="Point sélectionné",
    ).add_to(m)

    map_state = st_folium(
        m,
        height=map_height,
        width=None,
        returned_objects=["last_clicked"],
        key=f"{key}:map",
    )

    # ─── Synchronisation clic → inputs ──────────────────────────────────
    clicked = (map_state or {}).get("last_clicked")
    if clicked is not None:
        new_pair = (clicked["lat"], clicked["lng"])
        prev_pair = st.session_state.get(last_click_key)
        if prev_pair != new_pair:
            # Clamp dans l'emprise des données
            new_lat = max(lat_min, min(lat_max, float(new_pair[0])))
            new_lon = max(lon_min, min(lon_max, float(new_pair[1])))
            st.session_state[lat_key] = new_lat
            st.session_state[lon_key] = new_lon
            st.session_state[last_click_key] = new_pair
            # Rerun pour repositionner le marker sur le clic.
            st.rerun()

    # ─── Number inputs (toujours éditables) ─────────────────────────────
    c1, c2 = st.columns(2)
    with c1:
        lat = st.number_input(
            "Latitude",
            min_value=float(lat_min),
            max_value=float(lat_max),
            step=0.1,
            key=lat_key,
        )
    with c2:
        lon = st.number_input(
            "Longitude",
            min_value=float(lon_min),
            max_value=float(lon_max),
            step=0.1,
            key=lon_key,
        )

    return float(lat), float(lon)
