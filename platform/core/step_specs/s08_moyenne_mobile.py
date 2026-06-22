"""StepSpec #8 — moyenne mobile centrée des anomalies SST.

Spécificité : `st.slider("Fenêtre", 1, 12)` dans ①, intégré au hash.
Intermédiaire : pour un pixel saisi, série brute + série lissée superposées.
Résultat : raster temporel comme #2 (slider sur les pas de temps valides).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import streamlit as st
import xarray as xr

from config.defaults import (
    FENETRE_MOBILE_DEFAULT,
    FENETRE_MOBILE_MAX,
    FENETRE_MOBILE_MIN,
    LAT_MAX,
    LAT_MIN,
    LON_MAX,
    LON_MIN,
)
from config.paths import PRECOMPUTED_DIRS
from core import temporel
from core.colormaps import anomaly_kwargs
from core.pedagogy import (
    cached_geotiff_bytes,
    lazy_download_button,
    render_raster,
    render_timeseries,
)
from core.persistence import new_run_dir_with_hash
from core.step_spec import RunContext, StepSpec
from core.ui_point import render_point_picker
from core.validation import Check


STEP_ID = "S08_ma"
WINDOW_KEY = f"{STEP_ID}:window"


def _current_window() -> int:
    return int(st.session_state.get(WINDOW_KEY, FENETRE_MOBILE_DEFAULT))


# ─── params_signature ───────────────────────────────────────────────────────

def _params_signature() -> str:
    return f"w{_current_window()}"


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

    da = up.payload
    n_time = int(da.sizes.get("time", 0))
    window = _current_window()
    checks.append(
        Check(
            id="anom_present",
            level="error",
            label="Anomalies mensuelles",
            ok="time" in da.dims and n_time > 0,
            detail=f"{n_time} pas de temps, grille "
                   f"{da.sizes.get('lat', '?')}×{da.sizes.get('lon', '?')}",
        )
    )
    checks.append(
        Check(
            id="window_vs_time",
            level="error",
            label="Fenêtre ≤ longueur série",
            ok=window <= n_time,
            detail=(
                f"Fenêtre {window} mois pour une série de {n_time} mois — "
                "fenêtre trop large." if window > n_time
                else f"Fenêtre {window} ≤ {n_time} ✓"
            ),
        )
    )
    return checks


# ─── render_inputs (carte ①) ────────────────────────────────────────────────

def _render_inputs(ctx: RunContext) -> None:
    st.slider(
        "Fenêtre (mois)",
        min_value=FENETRE_MOBILE_MIN,
        max_value=FENETRE_MOBILE_MAX,
        value=int(st.session_state.get(WINDOW_KEY, FENETRE_MOBILE_DEFAULT)),
        step=1,
        key=WINDOW_KEY,
        help=(
            "Largeur de la fenêtre glissante (centrée). 12 mois = lissage "
            "annuel ; 1 mois = aucun lissage."
        ),
    )

    up = ctx.upstream.get("monthly_anomalies")
    if up is not None and up.payload is not None:
        da = up.payload
        t = da.time.values
        st.markdown(
            f"**Anomalies mensuelles en entrée :** {len(t)} pas de temps, "
            f"de `{str(t[0])[:7]}` à `{str(t[-1])[:7]}`, grille "
            f"{da.sizes.get('lat', '?')}×{da.sizes.get('lon', '?')}."
        )


# ─── render_intermediate (carte ③) — série brute vs lissée à un pixel ──────

def _render_intermediate(ctx: RunContext) -> None:
    up = ctx.upstream.get("monthly_anomalies")
    if up is None or up.payload is None:
        st.info("Sélectionnez les anomalies mensuelles dans la carte ①.")
        return

    da = up.payload
    window = _current_window()
    st.markdown(
        f"**Pour un pixel donné, on voit la série brute mensuelle et la même "
        f"série lissée sur {window} mois (fenêtre centrée).** Les `{window // 2}` "
        "premiers et derniers points sont NaN (fenêtre non pleine)."
    )

    lat, lon = render_point_picker(
        lat_min=LAT_MIN,
        lat_max=LAT_MAX,
        lon_min=LON_MIN,
        lon_max=LON_MAX,
        key=f"{STEP_ID}:itm",
    )

    try:
        series = da.sel(lat=lat, lon=lon, method="nearest")
        smoothed = (
            series.rolling(time=window, center=True, min_periods=window)
            .mean(skipna=True)
        )
        times = series.time.values
        render_timeseries(
            times,
            series.values,
            title=f"Anomalie SST à ({lat:.2f}, {lon:.2f})",
            y_label="ΔSST (°C)",
            trend_line=smoothed.values,
            trend_label=f"Moyenne mobile {window} mois",
            series_label="Anomalie brute",
            trend_color="#DC2626",
        )
    except Exception as e:  # noqa: BLE001
        st.warning(f"Décomposition indisponible : {e}")


# ─── compute ────────────────────────────────────────────────────────────────

@dataclass
class _MovResult:
    da: xr.DataArray   # (time, lat, lon)
    window: int
    run_dir: Path


def _compute(ctx: RunContext) -> _MovResult:
    up = ctx.upstream.get("monthly_anomalies")
    if up is None or up.payload is None:
        raise RuntimeError("Anomalies mensuelles indispensables au calcul.")
    window = _current_window()
    run_out = new_run_dir_with_hash(
        STEP_ID, ctx.hash() + f"_{_params_signature()}"
    )
    with st.status(f"Moyenne mobile {window} mois…", expanded=True) as status:
        bar = st.progress(0.0)

        def _cb(p: float, msg: str) -> None:
            bar.progress(min(max(p, 0.0), 1.0), text=msg)

        mov = temporel.compute_moving_average(
            monthly_anomalies=up.payload,
            output_dir=run_out,
            window=window,
            progress=_cb,
        )
        status.update(label="Moyenne mobile terminée.", state="complete")
    return _MovResult(da=mov, window=window, run_dir=run_out)


# ─── restore_from_disk ──────────────────────────────────────────────────────

def _restore_from_disk(run_dir: Path, ctx: RunContext) -> _MovResult:
    window = _current_window()
    nc_path = (
        run_dir
        / temporel.OUT_DIRNAME.format(window=window)
        / temporel.NC_PATTERN.format(window=window)
    )
    if not nc_path.is_file():
        raise FileNotFoundError(f"NetCDF moyenne mobile introuvable : {nc_path}")
    ds = xr.open_dataset(nc_path)
    var_name = f"sst_anomaly_moving_mean_{window}m"
    da = (
        ds[var_name]
        if var_name in ds.data_vars
        else next(iter(ds.data_vars.values()))
    )
    return _MovResult(da=da, window=window, run_dir=run_dir)


# ─── render_result (carte ④) ────────────────────────────────────────────────

def _render_result(result: _MovResult, ctx: RunContext) -> None:
    valid_idx = [
        i for i in range(result.da.time.size)
        if not bool(result.da.isel(time=i).isnull().all())
    ]
    if not valid_idx:
        st.error("Tous les pas de temps sont NaN (fenêtre trop large ?).")
        return
    idx = st.select_slider(
        "Pas de temps",
        options=valid_idx,
        value=valid_idx[len(valid_idx) // 2],
        format_func=lambda i: str(result.da.time.values[i])[:7],
        key=f"{STEP_ID}:res_idx",
    )
    da = result.da.isel(time=idx)
    png = render_raster(
        da,
        title=f"Anomalie SST (MA {result.window} mois) — "
              f"{str(da.time.values)[:7]}",
        cbar_label="ΔSST (°C)",
        **anomaly_kwargs(),
    )

    c1, c2, c3 = st.columns(3)
    with c1:
        if png is not None:
            st.download_button(
                "PNG",
                data=png,
                file_name=f"MA{result.window}_{str(da.time.values)[:7]}.png",
                mime="image/png",
                key=f"{STEP_ID}:res_png",
            )
    with c2:
        st.download_button(
            "GeoTIFF",
            data=cached_geotiff_bytes(
                f"{STEP_ID}:{result.run_dir.name}:{idx}", da
            ),
            file_name=f"SST_Anom_MA{result.window}_{str(da.time.values)[:7]}.tif",
            mime="image/tiff",
            key=f"{STEP_ID}:res_tif",
        )
    with c3:
        lazy_download_button(
            label="NetCDF complet",
            file_path=result.run_dir
            / temporel.OUT_DIRNAME.format(window=result.window)
            / temporel.NC_PATTERN.format(window=result.window),
            download_name=f"SST_Anomalies_MoyenneMobile_{result.window}mois.nc",
            mime="application/x-netcdf",
            key=f"{STEP_ID}:res_nc",
        )


# ─── SPEC exportée ──────────────────────────────────────────────────────────

SPEC = StepSpec(
    step_id=STEP_ID,
    title="Moyenne mobile des anomalies SST",
    method_latex=(
        r"\text{MA}_w(t, p) = \frac{1}{w} \sum_{i=-w/2}^{w/2 - 1} "
        r"\Delta\text{SST}(t + i, p)"
    ),
    method_blurb=(
        "Pour chaque pixel `p`, on remplace l'anomalie à l'instant `t` par la "
        "**moyenne des `w` valeurs autour de `t`** (fenêtre centrée). Lisse "
        "le bruit haute-fréquence et fait ressortir les tendances "
        "saisonnières/inter-annuelles. Les `w/2` bords restent NaN tant que "
        "la fenêtre n'est pas pleine."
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
