"""StepSpec #10 — SST brute, série temporelle + tendance + carte pixel-wise.

Le calcul principal est rapide (extraction d'une série + régression linéaire
1D). La **carte pixel-wise** des pentes est lourde (~10⁶ régressions) :
elle est rendue **on-demand** par un bouton séparé dans la carte ④, avec sa
propre persistance disque.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import streamlit as st
import xarray as xr

from config.defaults import LAT_MAX, LAT_MIN, LON_MAX, LON_MIN
from core import tendance
from core.colormaps import sst_kwargs
from core.dates import list_files_in_period
from core.geometry import extract_global_mean, extract_point_series
from core.io_sst import load_and_prepare_sst, load_stack
from core.pedagogy import (
    cached_geotiff_bytes,
    render_files_overview,
    render_raster,
    render_timeseries,
)
from core.persistence import new_run_dir_with_hash
from core.step_spec import RunContext, StepSpec
from core.tendance import TrendResult
from core.ui_point import render_point_picker
from core.validation import (
    Check,
    check_monthly_gaps,
    check_period_bounds,
    check_period_within_available,
    check_source_dir,
)


STEP_ID = "S10_trend"
MODE_KEY = f"{STEP_ID}:mode"
LAT_INTERN_KEY = f"{STEP_ID}:input_lat"
LON_INTERN_KEY = f"{STEP_ID}:input_lon"

MODE_GLOBAL = "Moyenne spatiale globale"
MODE_POINT = "Point précis"


@st.cache_data(show_spinner=False)
def _cached_load_sample(file_path: str, mtime: float) -> xr.DataArray:
    return load_and_prepare_sst(Path(file_path))


def _current_mode() -> str:
    return st.session_state.get(MODE_KEY, MODE_GLOBAL)


def _current_point() -> tuple[float, float]:
    return (
        float(st.session_state.get(f"{STEP_ID}:itm:lat", (LAT_MIN + LAT_MAX) / 2)),
        float(st.session_state.get(f"{STEP_ID}:itm:lon", (LON_MIN + LON_MAX) / 2)),
    )


# ─── params_signature ───────────────────────────────────────────────────────

def _params_signature() -> str:
    mode = _current_mode()
    if mode == MODE_POINT:
        lat, lon = _current_point()
        return f"p_{lat:.2f}_{lon:.2f}"
    return "g"


# ─── build_checks ───────────────────────────────────────────────────────────

def _build_checks(ctx: RunContext) -> list[Check]:
    src = ctx.sidebar.source_dir
    start, end = ctx.local_period
    checks: list[Check] = [
        check_source_dir(src),
        check_period_bounds(start, end),
        check_period_within_available(start, end, ctx.sidebar.available_period),
        check_monthly_gaps(src, start, end),
    ]
    if _current_mode() == MODE_POINT:
        lat, lon = _current_point()
        in_box = LAT_MIN <= lat <= LAT_MAX and LON_MIN <= lon <= LON_MAX
        checks.append(
            Check(
                id="point_in_grid",
                level="error",
                label="Point dans l'emprise",
                ok=in_box,
                detail=f"({lat:.2f}, {lon:.2f}) ∈ "
                       f"[{LAT_MIN}..{LAT_MAX}] × [{LON_MIN}..{LON_MAX}]",
            )
        )
    return checks


# ─── render_inputs (carte ①) ────────────────────────────────────────────────

def _render_inputs(ctx: RunContext) -> None:
    st.radio(
        "Mode d'analyse",
        options=[MODE_GLOBAL, MODE_POINT],
        index=0 if _current_mode() == MODE_GLOBAL else 1,
        key=MODE_KEY,
        horizontal=True,
        help=(
            "Global : moyenne sur toute l'emprise → 1 série. "
            "Point : pixel le plus proche d'un lat/lon → 1 série."
        ),
    )

    if _current_mode() == MODE_POINT:
        render_point_picker(
            lat_min=LAT_MIN,
            lat_max=LAT_MAX,
            lon_min=LON_MIN,
            lon_max=LON_MAX,
            key=f"{STEP_ID}:itm",
        )

    src = ctx.sidebar.source_dir
    start, end = ctx.local_period
    files = []
    try:
        files = list_files_in_period(src, start, end)
    except Exception:
        pass
    render_files_overview(files)


# ─── render_intermediate (carte ③) — aperçu spatial ─────────────────────────

def _render_intermediate(ctx: RunContext) -> None:
    src = ctx.sidebar.source_dir
    start, end = ctx.local_period
    files = list_files_in_period(src, start, end)
    if not files:
        st.info("Aucun fichier sur cette période.")
        return
    mode = _current_mode()
    st.markdown(
        "**Voici la carte SST du 1er mois retenu.** "
        + (
            "On va calculer la moyenne spatiale de cette emprise pour chaque "
            "mois → 1 série temporelle."
            if mode == MODE_GLOBAL
            else "Le point rouge montre le pixel qui sera extrait pour la série."
        )
    )
    try:
        f = files[0]
        sample = _cached_load_sample(str(f), f.stat().st_mtime)
        render_raster(
            sample,
            title=f"SST — {f.name}",
            cbar_label="SST (°C)",
            **sst_kwargs(),
        )
        if mode == MODE_POINT:
            lat, lon = _current_point()
            st.caption(
                f"Pixel extrait : **({lat:.2f}, {lon:.2f})** "
                "(plus proche voisin sur la grille)."
            )
    except Exception as e:  # noqa: BLE001
        st.warning(f"Aperçu indisponible : {e}")


# ─── compute ────────────────────────────────────────────────────────────────

@dataclass
class _TrendResult:
    mode: str
    lat: float | None
    lon: float | None
    times: np.ndarray
    values: np.ndarray
    trend: TrendResult
    run_dir: Path


def _save_series_marker(run_dir: Path, result: _TrendResult) -> None:
    """Sérialise la série + métriques dans `series.json` pour la restauration."""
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


def _compute(ctx: RunContext) -> _TrendResult:
    src = ctx.sidebar.source_dir
    start, end = ctx.local_period
    files = list_files_in_period(src, start, end)
    if not files:
        raise RuntimeError("Aucun fichier SST_YYYY_MM.nc trouvé dans la période.")
    run_out = new_run_dir_with_hash(STEP_ID, ctx.hash() + f"_{_params_signature()}")
    with st.status("Empilement et extraction…", expanded=True) as status:
        bar = st.progress(0.0)
        bar.progress(0.1, text="Lecture des NetCDF…")
        cube = load_stack(files)
        bar.progress(0.7, text="Extraction de la série + tendance…")
        if _current_mode() == MODE_POINT:
            lat, lon = _current_point()
            times, values = extract_point_series(cube, lat, lon)
        else:
            lat, lon = None, None
            times, values = extract_global_mean(cube)
        trend = tendance.series_trend(times, values)
        bar.progress(1.0, text="OK")
        status.update(label="Série + tendance calculées.", state="complete")
    result = _TrendResult(
        mode=_current_mode(),
        lat=lat,
        lon=lon,
        times=times,
        values=values,
        trend=trend,
        run_dir=run_out,
    )
    _save_series_marker(run_out, result)
    return result


# ─── restore_from_disk ──────────────────────────────────────────────────────

def _restore_from_disk(run_dir: Path, ctx: RunContext) -> _TrendResult:
    marker_path = run_dir / "series.json"
    if not marker_path.is_file():
        raise FileNotFoundError(f"`{marker_path.name}` introuvable dans `{run_dir.name}`.")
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
    return _TrendResult(
        mode=data["mode"],
        lat=data.get("lat"),
        lon=data.get("lon"),
        times=times,
        values=values,
        trend=trend,
        run_dir=run_dir,
    )


# ─── render_result (carte ④) ────────────────────────────────────────────────

PIXELWISE_NC = "trend_pixelwise.nc"


def _render_result(result: _TrendResult, ctx: RunContext) -> None:
    # Métriques
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Tendance / an", f"{result.trend.slope_per_year:+.4f} °C")
    m2.metric("Tendance / décennie", f"{result.trend.slope_per_decade:+.3f} °C")
    m3.metric("R²", f"{result.trend.r_squared:.3f}")
    m4.metric("p-value", f"{result.trend.p_value:.3g}")

    if result.mode == "Point précis":
        title = f"SST au point ({result.lat:.2f}, {result.lon:.2f})"
        y_label = "SST (°C)"
    else:
        title = "SST — moyenne spatiale globale"
        y_label = "SST moyenne (°C)"

    png = render_timeseries(
        result.times,
        result.values,
        title=title,
        y_label=y_label,
        trend_line=result.trend.trend_line,
        trend_label=f"Tendance {result.trend.slope_per_year:+.3f} °C/an",
        series_label="Série mensuelle",
    )

    c1, c2 = st.columns(2)
    with c1:
        if png is not None:
            st.download_button(
                "PNG série",
                data=png,
                file_name="SST_serie_tendance.png",
                mime="image/png",
                key=f"{STEP_ID}:res_png",
            )
    with c2:
        # CSV minimal pour usage tableur / report
        csv = "date,value,trend_line\n"
        for t, v, tl in zip(result.times, result.values, result.trend.trend_line):
            csv += f"{str(t)[:7]},{v},{tl}\n"
        st.download_button(
            "CSV série",
            data=csv.encode("utf-8"),
            file_name="SST_serie_tendance.csv",
            mime="text/csv",
            key=f"{STEP_ID}:res_csv",
        )

    # ─── Carte pixel-wise (lourde, bouton dédié) ──────────────────────────
    st.divider()
    st.subheader("Carte pixel-wise des pentes de tendance")
    st.caption(
        "Régression linéaire pixel-par-pixel sur tout le cube. "
        "**Calcul lourd (~10⁶ régressions) — peut prendre plusieurs minutes.**"
    )

    nc_path = result.run_dir / PIXELWISE_NC
    has_pixelwise = nc_path.is_file()

    if has_pixelwise:
        st.success(f"Carte pixel-wise déjà calculée : `{nc_path.name}` (restaurée du disque).")
    else:
        if st.button(
            "Calculer la carte pixel-wise",
            type="secondary",
            key=f"{STEP_ID}:btn_px",
        ):
            with st.status("Régression pixel-par-pixel…", expanded=True) as status:
                files = list_files_in_period(
                    ctx.sidebar.source_dir,
                    ctx.local_period[0],
                    ctx.local_period[1],
                )
                cube = load_stack(files)
                ds = tendance.pixelwise_trend(cube)
                ds.to_netcdf(nc_path)
                status.update(label="Carte pixel-wise prête.", state="complete")
            has_pixelwise = True

    if has_pixelwise:
        ds_px = xr.open_dataset(nc_path)
        layer = st.selectbox(
            "Couche à afficher",
            ["slope", "p_value", "r_squared"],
            format_func=lambda v: {
                "slope": "Pente (°C/an)",
                "p_value": "p-value",
                "r_squared": "R²",
            }[v],
            key=f"{STEP_ID}:px_layer",
        )
        da_px = ds_px[layer]
        cmap_px = "RdBu_r" if layer == "slope" else "viridis"
        cbar_px = {"slope": "°C/an", "p_value": "p", "r_squared": "R²"}[layer]
        png_px = render_raster(
            da_px,
            title=f"Tendance pixel-wise — {layer}",
            cbar_label=cbar_px,
            cmap=cmap_px,
        )
        d1, d2 = st.columns(2)
        with d1:
            if png_px is not None:
                st.download_button(
                    "PNG carte",
                    data=png_px,
                    file_name=f"trend_pixelwise_{layer}.png",
                    mime="image/png",
                    key=f"{STEP_ID}:px_png",
                )
        with d2:
            st.download_button(
                "GeoTIFF",
                data=cached_geotiff_bytes(
                    f"{STEP_ID}:{result.run_dir.name}:px:{layer}", da_px
                ),
                file_name=f"SST_trend_{layer}.tif",
                mime="image/tiff",
                key=f"{STEP_ID}:px_tif",
            )


# ─── SPEC exportée ──────────────────────────────────────────────────────────

SPEC = StepSpec(
    step_id=STEP_ID,
    title="SST brute et tendance temporelle",
    method_latex=r"\text{SST}(t) = \alpha + \beta \cdot t + \varepsilon",
    method_blurb=(
        "Régression linéaire **ordinaire** sur la série mensuelle de SST. "
        "La pente `β` (en °C/an) est l'**estimation du réchauffement** sur "
        "la période. **R²** indique la qualité d'ajustement, **p-value** la "
        "significativité statistique de la pente."
    ),
    needs_upstream=(),
    canonical_artifact_dirs={},
    build_checks=_build_checks,
    render_inputs_preview=_render_inputs,
    render_intermediate=_render_intermediate,
    compute=_compute,
    render_result=_render_result,
    restore_from_disk=_restore_from_disk,
    params_signature=_params_signature,
)
