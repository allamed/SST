"""StepSpec #9 — graphe d'évolution des anomalies SST en 3 modes.

Modes :
- **Global** : moyenne spatiale sur toute l'emprise → 1 série.
- **Emprise géographique** : moyenne sur un polygone (uploadé en Shapefile
  ou dessiné sur la carte) → 1 série.
- **Point précis** : extraction au pixel le plus proche d'un lat/lon → 1 série.

Le mode et ses paramètres entrent dans `params_signature` pour que le hash
distingue correctement les runs.
"""

from __future__ import annotations

import hashlib
import io
import json
from dataclasses import dataclass
from pathlib import Path

import folium
import geopandas as gpd
import numpy as np
import streamlit as st
import xarray as xr
from folium.plugins import Draw
from streamlit_folium import st_folium

from config.defaults import LAT_MAX, LAT_MIN, LON_MAX, LON_MIN
from config.paths import PRECOMPUTED_DIRS
from core import tendance
from core.geometry import (
    extract_global_mean,
    extract_point_series,
    extract_polygon_mean,
    geojson_to_gdf,
    shapefile_upload_to_gdf,
)
from core.pedagogy import render_timeseries
from core.persistence import new_run_dir_with_hash
from core.step_spec import RunContext, StepSpec
from core.tendance import TrendResult
from core.ui_point import make_basemap, render_point_picker
from core.validation import Check


STEP_ID = "S09_anom_evo"
MODE_KEY = f"{STEP_ID}:mode"
GDF_KEY = f"{STEP_ID}:gdf"          # GeoDataFrame en mémoire (emprise active)
GDF_SOURCE_KEY = f"{STEP_ID}:gdf_source"  # "shapefile" | "drawing"

MODE_GLOBAL = "Moyenne spatiale globale"
MODE_AREA = "Emprise géographique"
MODE_POINT = "Point précis"


def _current_mode() -> str:
    return st.session_state.get(MODE_KEY, MODE_GLOBAL)


def _current_point() -> tuple[float, float]:
    return (
        float(st.session_state.get(f"{STEP_ID}:itm:lat", (LAT_MIN + LAT_MAX) / 2)),
        float(st.session_state.get(f"{STEP_ID}:itm:lon", (LON_MIN + LON_MAX) / 2)),
    )


def _current_gdf() -> gpd.GeoDataFrame | None:
    return st.session_state.get(GDF_KEY)


def _gdf_signature(gdf: gpd.GeoDataFrame) -> str:
    """Hash stable d'une emprise (WKT concaténé)."""
    wkt = ";".join(str(g) for g in gdf.geometry)
    return hashlib.sha1(wkt.encode("utf-8")).hexdigest()[:8]


# ─── params_signature ───────────────────────────────────────────────────────

def _params_signature() -> str:
    mode = _current_mode()
    if mode == MODE_POINT:
        lat, lon = _current_point()
        return f"p_{lat:.2f}_{lon:.2f}"
    if mode == MODE_AREA:
        gdf = _current_gdf()
        if gdf is None or gdf.empty:
            return "poly_none"
        return f"poly_{_gdf_signature(gdf)}"
    return "g"


# ─── build_checks ───────────────────────────────────────────────────────────

def _build_checks(ctx: RunContext) -> list[Check]:
    checks: list[Check] = []
    up = ctx.upstream.get("monthly_anomalies")
    if up is None or up.payload is None:
        checks.append(
            Check(
                id="anom_present",
                level="error",
                label="Anomalies mensuelles",
                ok=False,
                detail="Aucune source d'anomalies sélectionnée.",
            )
        )
        return checks
    checks.append(
        Check(
            id="anom_present",
            level="error",
            label="Anomalies mensuelles",
            ok=True,
            detail=f"{int(up.payload.sizes.get('time', 0))} pas de temps",
        )
    )

    mode = _current_mode()
    if mode == MODE_POINT:
        lat, lon = _current_point()
        in_box = LAT_MIN <= lat <= LAT_MAX and LON_MIN <= lon <= LON_MAX
        checks.append(
            Check(
                id="point_in_grid",
                level="error",
                label="Point dans l'emprise",
                ok=in_box,
                detail=f"({lat:.2f}, {lon:.2f})",
            )
        )
    elif mode == MODE_AREA:
        gdf = _current_gdf()
        checks.append(
            Check(
                id="area_present",
                level="error",
                label="Emprise géographique",
                ok=gdf is not None and not gdf.empty,
                detail=(
                    f"{len(gdf)} géométrie(s) "
                    f"(source : {st.session_state.get(GDF_SOURCE_KEY, 'inconnue')})"
                    if gdf is not None and not gdf.empty
                    else "Aucune emprise définie."
                ),
            )
        )
    return checks


# ─── render_inputs (carte ①) ────────────────────────────────────────────────

def _render_inputs(ctx: RunContext) -> None:
    st.radio(
        "Mode d'analyse",
        options=[MODE_GLOBAL, MODE_AREA, MODE_POINT],
        index=[MODE_GLOBAL, MODE_AREA, MODE_POINT].index(_current_mode()),
        key=MODE_KEY,
        horizontal=True,
        help=(
            "Global = toute l'emprise · Emprise = polygone (Shapefile ou "
            "dessiné) · Point = pixel d'un lat/lon."
        ),
    )

    mode = _current_mode()

    if mode == MODE_AREA:
        st.markdown(
            "Définissez l'emprise : Shapefile **(`.shp` + `.shx` + `.dbf` + "
            "`.prj`)** OU polygone dessiné sur la carte."
        )
        uploaded = st.file_uploader(
            "Bundle Shapefile",
            type=["shp", "shx", "dbf", "prj", "cpg"],
            accept_multiple_files=True,
            key=f"{STEP_ID}:upload",
        )
        if uploaded:
            try:
                gdf = shapefile_upload_to_gdf(uploaded)
                st.session_state[GDF_KEY] = gdf
                st.session_state[GDF_SOURCE_KEY] = "shapefile"
                st.success(f"Shapefile chargé : {len(gdf)} géométrie(s).")
            except Exception as e:  # noqa: BLE001
                st.error(f"Erreur Shapefile : {e}")
        else:
            # File_uploader vidé (clic sur l'X) → on purge l'emprise active si
            # c'était bien un Shapefile, pour qu'elle disparaisse aussi du
            # rendu folium et du panneau de validation.
            if st.session_state.get(GDF_SOURCE_KEY) == "shapefile":
                st.session_state.pop(GDF_KEY, None)
                st.session_state.pop(GDF_SOURCE_KEY, None)

        st.markdown("**…ou dessinez un polygone sur la carte :**")
        m = make_basemap(
            location=[(LAT_MIN + LAT_MAX) / 2, (LON_MIN + LON_MAX) / 2],
            zoom_start=5,
        )
        folium.Rectangle(
            bounds=[[LAT_MIN, LON_MIN], [LAT_MAX, LON_MAX]],
            color="#0EA5E9",
            weight=1,
            fill=False,
            tooltip="Emprise des données",
        ).add_to(m)

        # Si un Shapefile est actuellement actif, on le rend visuellement
        # par-dessus la basemap pour que l'utilisateur voie son emprise.
        active_gdf = _current_gdf()
        active_source = st.session_state.get(GDF_SOURCE_KEY)
        if (
            active_gdf is not None
            and not active_gdf.empty
            and active_source == "shapefile"
        ):
            try:
                gdf_4326 = active_gdf.to_crs("EPSG:4326")
                folium.GeoJson(
                    data=gdf_4326.__geo_interface__,
                    style_function=lambda _x: {
                        "fillColor": "#F59E0B",
                        "color": "#F59E0B",
                        "weight": 2,
                        "fillOpacity": 0.30,
                    },
                    tooltip="Emprise Shapefile",
                ).add_to(m)
                minx, miny, maxx, maxy = gdf_4326.total_bounds
                # Zoom automatique sur le polygone uploadé.
                m.fit_bounds([[miny, minx], [maxy, maxx]])
            except Exception as e:  # noqa: BLE001
                st.warning(f"Affichage Shapefile : {e}")

        Draw(
            export=False,
            position="topleft",
            draw_options={
                "polyline": False,
                "circle": False,
                "circlemarker": False,
                "marker": False,
                "rectangle": True,
                "polygon": True,
            },
            edit_options={"edit": True, "remove": True},
        ).add_to(m)
        map_state = st_folium(
            m,
            height=380,
            width=None,
            returned_objects=["last_active_drawing"],
            key=f"{STEP_ID}:area_map",
        )
        drawing = (map_state or {}).get("last_active_drawing")
        if drawing and st.session_state.get(GDF_SOURCE_KEY) != "shapefile":
            try:
                gdf = geojson_to_gdf(drawing)
                st.session_state[GDF_KEY] = gdf
                st.session_state[GDF_SOURCE_KEY] = "drawing"
            except Exception as e:  # noqa: BLE001
                st.warning(f"Polygone non parseable : {e}")

        gdf = _current_gdf()
        if gdf is not None and not gdf.empty:
            st.caption(
                f"**Emprise active** : `{st.session_state.get(GDF_SOURCE_KEY)}` "
                f"— {len(gdf)} géométrie(s), hash `{_gdf_signature(gdf)}`."
            )

    elif mode == MODE_POINT:
        render_point_picker(
            lat_min=LAT_MIN,
            lat_max=LAT_MAX,
            lon_min=LON_MIN,
            lon_max=LON_MAX,
            key=f"{STEP_ID}:itm",
        )

    up = ctx.upstream.get("monthly_anomalies")
    if up is not None and up.payload is not None:
        da = up.payload
        t = da.time.values
        st.markdown(
            f"**Anomalies en entrée :** {len(t)} mois de "
            f"`{str(t[0])[:7]}` → `{str(t[-1])[:7]}`."
        )


# ─── render_intermediate (carte ③) — aperçu spatial ─────────────────────────

def _render_intermediate(ctx: RunContext) -> None:
    up = ctx.upstream.get("monthly_anomalies")
    if up is None or up.payload is None:
        st.info("Sélectionnez les anomalies mensuelles dans la carte ①.")
        return
    da = up.payload
    mode = _current_mode()

    st.markdown(
        "**Voici ce qui sera moyenné pour produire la série.** "
        + (
            "Mode global : toute l'emprise est moyennée mois-par-mois."
            if mode == MODE_GLOBAL
            else "Mode emprise : la zone bleue est moyennée mois-par-mois."
            if mode == MODE_AREA
            else "Mode point : un seul pixel est extrait mois-par-mois."
        )
    )

    # Affiche le 1er pas de temps comme aperçu spatial.
    try:
        first = da.isel(time=0)
        import matplotlib.pyplot as plt
        import matplotlib.patches as mpatches
        fig, ax = plt.subplots(figsize=(8, 5))
        first.plot(ax=ax, cmap="RdBu_r", robust=True, add_colorbar=True,
                   cbar_kwargs={"label": "ΔSST (°C)"})
        ax.set_title(f"Anomalie SST — {str(first.time.values)[:7]} (aperçu)")
        ax.set_xlabel("Longitude")
        ax.set_ylabel("Latitude")

        if mode == MODE_POINT:
            lat, lon = _current_point()
            ax.scatter([lon], [lat], color="#DC2626", s=80, marker="x",
                       linewidths=3, label=f"Point ({lat:.2f}, {lon:.2f})")
            ax.legend(loc="upper right")
        elif mode == MODE_AREA:
            gdf = _current_gdf()
            if gdf is not None and not gdf.empty:
                gdf_4326 = gdf.to_crs("EPSG:4326")
                gdf_4326.boundary.plot(ax=ax, color="#0EA5E9", linewidth=2.5,
                                        label="Emprise")
                ax.legend(loc="upper right")

        buf = io.BytesIO()
        fig.savefig(buf, format="png", dpi=110, bbox_inches="tight")
        plt.close(fig)
        st.image(buf.getvalue(), width="stretch")

        # Métriques pédagogiques
        if mode == MODE_AREA:
            gdf = _current_gdf()
            if gdf is not None and not gdf.empty:
                try:
                    test_times, test_values = extract_polygon_mean(
                        da.isel(time=slice(0, 3)), gdf
                    )
                    n_valid = int(np.sum(np.isfinite(test_values)))
                    st.caption(
                        f"Test rapide sur 3 mois : {n_valid}/3 valeurs valides "
                        "(les NaN indiquent que l'emprise tombe hors océan)."
                    )
                except Exception as e:  # noqa: BLE001
                    st.warning(f"Test emprise impossible : {e}")
    except Exception as e:  # noqa: BLE001
        st.warning(f"Aperçu indisponible : {e}")


# ─── compute ────────────────────────────────────────────────────────────────

@dataclass
class _SerieResult:
    mode: str
    lat: float | None
    lon: float | None
    times: np.ndarray
    values: np.ndarray
    trend: TrendResult
    run_dir: Path


def _save_marker(run_dir: Path, result: _SerieResult) -> None:
    marker = {
        "mode": result.mode,
        "lat": result.lat,
        "lon": result.lon,
        "times": [str(t) for t in result.times],
        "values": [float(v) if np.isfinite(v) else None for v in result.values],
        "trend": {
            "slope_per_year": result.trend.slope_per_year,
            "slope_per_decade": result.trend.slope_per_decade,
            "intercept": result.trend.intercept,
            "r_squared": result.trend.r_squared,
            "p_value": result.trend.p_value,
            "std_err": result.trend.std_err,
            "trend_line": [
                float(v) if np.isfinite(v) else None
                for v in result.trend.trend_line
            ],
        },
    }
    (run_dir / "series.json").write_text(json.dumps(marker), encoding="utf-8")


def _compute(ctx: RunContext) -> _SerieResult:
    up = ctx.upstream.get("monthly_anomalies")
    if up is None or up.payload is None:
        raise RuntimeError("Anomalies mensuelles indispensables au calcul.")
    da = up.payload
    mode = _current_mode()

    run_out = new_run_dir_with_hash(
        STEP_ID, ctx.hash() + f"_{_params_signature()}"
    )

    if mode == MODE_GLOBAL:
        times, values = extract_global_mean(da)
        lat, lon = None, None
    elif mode == MODE_AREA:
        gdf = _current_gdf()
        if gdf is None or gdf.empty:
            raise RuntimeError("Emprise géographique non définie.")
        times, values = extract_polygon_mean(da, gdf)
        lat, lon = None, None
    else:
        lat, lon = _current_point()
        times, values = extract_point_series(da, lat, lon)

    trend = tendance.series_trend(times, values)
    result = _SerieResult(
        mode=mode, lat=lat, lon=lon,
        times=times, values=values, trend=trend, run_dir=run_out,
    )
    _save_marker(run_out, result)
    return result


# ─── restore_from_disk ──────────────────────────────────────────────────────

def _restore_from_disk(run_dir: Path, ctx: RunContext) -> _SerieResult:
    marker_path = run_dir / "series.json"
    if not marker_path.is_file():
        raise FileNotFoundError(f"`series.json` introuvable dans `{run_dir.name}`.")
    data = json.loads(marker_path.read_text(encoding="utf-8"))
    times = np.array([np.datetime64(t) for t in data["times"]])
    values = np.array(
        [v if v is not None else np.nan for v in data["values"]],
        dtype="float64",
    )
    t_line = np.array(
        [v if v is not None else np.nan for v in data["trend"]["trend_line"]],
        dtype="float64",
    )
    trend = TrendResult(
        slope_per_year=data["trend"]["slope_per_year"],
        slope_per_decade=data["trend"]["slope_per_decade"],
        intercept=data["trend"]["intercept"],
        r_squared=data["trend"]["r_squared"],
        p_value=data["trend"]["p_value"],
        std_err=data["trend"]["std_err"],
        trend_line=t_line,
    )
    return _SerieResult(
        mode=data["mode"],
        lat=data.get("lat"),
        lon=data.get("lon"),
        times=times,
        values=values,
        trend=trend,
        run_dir=run_dir,
    )


# ─── render_result (carte ④) ────────────────────────────────────────────────

def _render_result(result: _SerieResult, ctx: RunContext) -> None:
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Tendance / an", f"{result.trend.slope_per_year:+.4f} °C")
    m2.metric("Tendance / décennie", f"{result.trend.slope_per_decade:+.3f} °C")
    m3.metric("R²", f"{result.trend.r_squared:.3f}")
    m4.metric("p-value", f"{result.trend.p_value:.3g}")

    if result.mode == MODE_POINT:
        title = f"Anomalie SST au point ({result.lat:.2f}, {result.lon:.2f})"
    elif result.mode == MODE_AREA:
        title = "Anomalie SST moyenne sur l'emprise"
    else:
        title = "Anomalie SST moyenne (globale)"

    png = render_timeseries(
        result.times,
        result.values,
        title=title,
        y_label="ΔSST (°C)",
        trend_line=result.trend.trend_line,
        trend_label=f"Tendance {result.trend.slope_per_year:+.3f} °C/an",
        series_label="Anomalie mensuelle",
        series_color="teal",
        trend_color="darkgreen",
    )

    c1, c2 = st.columns(2)
    with c1:
        if png is not None:
            st.download_button(
                "PNG série",
                data=png,
                file_name="anomalie_evolution_tendance.png",
                mime="image/png",
                key=f"{STEP_ID}:res_png",
            )
    with c2:
        csv = "date,value,trend_line\n"
        for t, v, tl in zip(result.times, result.values, result.trend.trend_line):
            csv += f"{str(t)[:7]},{v},{tl}\n"
        st.download_button(
            "CSV série",
            data=csv.encode("utf-8"),
            file_name="anomalie_evolution_tendance.csv",
            mime="text/csv",
            key=f"{STEP_ID}:res_csv",
        )


# ─── SPEC exportée ──────────────────────────────────────────────────────────

SPEC = StepSpec(
    step_id=STEP_ID,
    title="Évolution temporelle des anomalies SST",
    method_latex=(
        r"\overline{\Delta\text{SST}}(t) = "
        r"\text{mean}_{p \in \mathcal{S}} \Delta\text{SST}(t, p)"
    ),
    method_blurb=(
        "On agrège spatialement les anomalies mensuelles selon la sélection "
        "`𝒮` (toute l'emprise, un polygone ou un seul pixel) puis on ajuste "
        "une **régression linéaire** sur la série obtenue. Utilisé pour "
        "comparer la dérive thermique de différentes zones côtières."
    ),
    needs_upstream=("monthly_anomalies",),
    canonical_artifact_dirs={
        "monthly_anomalies": PRECOMPUTED_DIRS["anomalies_mensuelles"],
    },
    build_checks=_build_checks,
    render_inputs_preview=_render_inputs,
    render_intermediate=_render_intermediate,
    compute=_compute,
    render_result=_render_result,
    restore_from_disk=_restore_from_disk,
    params_signature=_params_signature,
)
