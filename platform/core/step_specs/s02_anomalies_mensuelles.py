"""StepSpec de l'étape #2 — anomalies SST mensuelles & annuelles.

Combine les 3 axes du refactor pédagogique :
- période locale (héritée ou propre à l'étape),
- artefact amont = climatologie (session ou NetCDF disque),
- panneau de validation à 5 checks.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import streamlit as st
import xarray as xr

from config.paths import PRECOMPUTED_DIRS
from core import anomalies
from core.dates import list_files_in_period
from core.persistence import new_run_dir_with_hash
from core.colormaps import anomaly_kwargs, sst_kwargs
from core.io_sst import load_and_prepare_sst
from core.pedagogy import (
    cached_geotiff_bytes,
    lazy_download_button,
    render_files_overview,
    render_raster,
)
from core.step_spec import RunContext, StepSpec
from core.ui_artifact import store_artifact
from core.ui_period import MOIS_FR
from core.validation import (
    Check,
    check_climatology_compat,
    check_monthly_gaps,
    check_period_bounds,
    check_period_within_available,
    check_source_dir,
)


STEP_ID = "S02_anom_mensuelles"


@st.cache_data(show_spinner=False)
def _cached_load_sample(file_path: str, mtime: float) -> xr.DataArray:
    """Charge un seul fichier SST (1er de la période) pour l'aperçu/grille check."""
    return load_and_prepare_sst(Path(file_path))


def _sample_for_period(src_dir: Path, start, end) -> xr.DataArray | None:
    files = list_files_in_period(src_dir, start, end)
    if not files:
        return None
    p = files[0]
    return _cached_load_sample(str(p), p.stat().st_mtime)


# ─── build_checks ────────────────────────────────────────────────────────────

def _build_checks(ctx: RunContext) -> list[Check]:
    src = ctx.sidebar.source_dir
    start, end = ctx.local_period
    available = ctx.sidebar.available_period

    src_check = check_source_dir(src)
    bounds_check = check_period_bounds(start, end)
    within_check = check_period_within_available(start, end, available)
    gaps_check = check_monthly_gaps(src, start, end)

    # Climatologie : nécessite le sample SST pour comparer la grille.
    clim_ref = ctx.upstream.get("climatology")
    clim_da = clim_ref.payload if clim_ref is not None else None
    try:
        sample = _sample_for_period(src, start, end) if src_check.ok and bounds_check.ok else None
    except Exception:
        sample = None
    clim_check = check_climatology_compat(clim_da, sample)

    return [src_check, bounds_check, within_check, gaps_check, clim_check]


# ─── render_inputs_preview ──────────────────────────────────────────────────

def _render_inputs(ctx: RunContext) -> None:
    src = ctx.sidebar.source_dir
    start, end = ctx.local_period

    files = []
    try:
        files = list_files_in_period(src, start, end)
    except Exception:
        pass

    render_files_overview(files)

    if ctx.pedagogy_mode and files:
        with st.expander("Aperçu d'un fichier d'entrée (1er mois retenu)"):
            try:
                sample = _sample_for_period(src, start, end)
                if sample is not None:
                    render_raster(
                        sample,
                        title=f"SST — {files[0].name}",
                        cbar_label="SST (°C)",
                        **sst_kwargs(),
                    )
            except Exception as e:  # noqa: BLE001
                st.warning(f"Aperçu indisponible : {e}")


# ─── render_intermediate (carte ③) ──────────────────────────────────────────

def _render_intermediate(ctx: RunContext) -> None:
    clim_ref = ctx.upstream.get("climatology")
    if clim_ref is None or clim_ref.payload is None:
        st.info("Sélectionnez une climatologie pour visualiser la décomposition.")
        return

    src = ctx.sidebar.source_dir
    start, end = ctx.local_period
    files = list_files_in_period(src, start, end)
    if not files:
        st.info("Aucun fichier sur cette période — pas d'intermédiaire à afficher.")
        return

    st.markdown(
        "**Décomposition pour un mois donné.** Choisissez un mois ; on affiche "
        "la SST, la climatologie du mois calendaire correspondant, et la "
        "différence — c'est exactement ce que le calcul fait pour les "
        f"{len(files)} mois retenus."
    )

    idx = st.select_slider(
        "Mois à explorer",
        options=list(range(len(files))),
        value=0,
        format_func=lambda i: files[i].name.replace("SST_", "").replace(".nc", ""),
        key=f"{STEP_ID}:explore_idx",
    )

    f = files[idx]
    try:
        sst = _cached_load_sample(str(f), f.stat().st_mtime)
        from core.dates import parse_filename  # local pour éviter cycle d'imports

        parsed = parse_filename(f.name)
        if parsed is None:
            st.warning("Nom de fichier non parseable.")
            return
        _y, month = parsed
        clim_m = clim_ref.payload.sel(month=month)
        diff = sst - clim_m

        c1, c2, c3 = st.columns(3)
        with c1:
            st.markdown(f"**SST — {f.name}**")
            render_raster(sst, title="SST", cbar_label="°C", **sst_kwargs())
        with c2:
            st.markdown(f"**Climato — mois {month:02d}**")
            render_raster(clim_m, title="Climatologie", cbar_label="°C", **sst_kwargs())
        with c3:
            st.markdown("**Anomalie = SST − Climato**")
            render_raster(diff, title="Anomalie", cbar_label="ΔSST (°C)", **anomaly_kwargs())
    except Exception as e:  # noqa: BLE001
        st.warning(f"Décomposition indisponible : {e}")


# ─── compute (carte « Lancer ») ─────────────────────────────────────────────

@dataclass
class _AnomResult:
    monthly: xr.DataArray
    annual: xr.DataArray
    run_dir: Path


def _compute(ctx: RunContext) -> _AnomResult:
    clim_ref = ctx.upstream.get("climatology")
    if clim_ref is None or clim_ref.payload is None:
        raise RuntimeError("Climatologie indispensable au calcul des anomalies.")

    run_out = new_run_dir_with_hash(STEP_ID, ctx.hash())
    start, end = ctx.local_period

    with st.status("Anomalies mensuelles…", expanded=True) as status:
        bar1 = st.progress(0.0)

        def _cb_m(p: float, msg: str) -> None:
            bar1.progress(min(max(p, 0.0), 1.0), text=msg)

        monthly = anomalies.compute_monthly_anomalies(
            source_dir=ctx.sidebar.source_dir,
            climatology=clim_ref.payload,
            output_dir=run_out,
            period_start=start,
            period_end=end,
            progress=_cb_m,
        )
        status.update(label="Anomalies mensuelles OK.", state="running")

        bar2 = st.progress(0.0)

        def _cb_a(p: float, msg: str) -> None:
            bar2.progress(min(max(p, 0.0), 1.0), text=msg)

        annual = anomalies.compute_annual_anomalies(
            monthly_anomalies=monthly,
            output_dir=run_out,
            progress=_cb_a,
        )
        status.update(label="Anomalies annuelles OK.", state="complete")

    # Met à dispo des étapes aval (#7, #8, #9).
    store_artifact("monthly_anomalies", monthly)
    store_artifact("annual_anomalies", annual)
    # Compat : les pages 3 (Indicateurs) et 4 (Analyse temporelle) lisent encore
    # ces clés legacy en attendant leur propre migration vers le runner.
    st.session_state["anom_monthly_da"] = monthly
    st.session_state["anom_annual_da"] = annual
    st.session_state["anom_run_out"] = str(run_out)

    return _AnomResult(monthly=monthly, annual=annual, run_dir=run_out)


# ─── restore_from_disk (auto-restauration après refresh) ───────────────────

def _restore_from_disk(run_dir: Path, ctx: RunContext) -> _AnomResult:
    monthly_nc = run_dir / anomalies.OUT_DIR_MONTHLY / anomalies.NC_MONTHLY
    annual_nc = run_dir / anomalies.OUT_DIR_ANNUAL / anomalies.NC_ANNUAL
    monthly = anomalies.load_precomputed_monthly_anomalies(monthly_nc)
    ds_annual = xr.open_dataset(annual_nc)
    annual = ds_annual[anomalies.VAR_ANNUAL]
    # Compat : pages aval (#7, #8, #9) lisent encore ces clés legacy.
    store_artifact("monthly_anomalies", monthly)
    store_artifact("annual_anomalies", annual)
    st.session_state["anom_monthly_da"] = monthly
    st.session_state["anom_annual_da"] = annual
    st.session_state["anom_run_out"] = str(run_dir)
    return _AnomResult(monthly=monthly, annual=annual, run_dir=run_dir)


# ─── render_result (carte ④) ────────────────────────────────────────────────

def _render_result(result: _AnomResult, ctx: RunContext) -> None:
    sub_tabs = st.tabs(["Mensuel", "Annuel"])

    with sub_tabs[0]:
        m = result.monthly

        def _fmt_month(i: int) -> str:
            t = str(m.time.values[i])[:7]  # "YYYY-MM"
            y, mm = t.split("-")
            return f"{y}-{mm} — {MOIS_FR[int(mm)]}"

        idx = st.select_slider(
            "Mois à visualiser",
            options=list(range(len(m.time))),
            value=0,
            format_func=_fmt_month,
            key=f"{STEP_ID}:res_m_idx",
        )
        da_m = m.isel(time=idx)
        png_m = render_raster(
            da_m,
            title=f"Anomalie SST — {str(da_m.time.values)[:7]}",
            cbar_label="ΔSST (°C)",
            **anomaly_kwargs(),
        )
        c1, c2, c3 = st.columns(3)
        with c1:
            if png_m is not None:
                st.download_button(
                    "PNG",
                    data=png_m,
                    file_name=f"anomalie_{str(da_m.time.values)[:7]}.png",
                    mime="image/png",
                    key=f"{STEP_ID}:res_m_png",
                )
        with c2:
            st.download_button(
                "GeoTIFF",
                data=cached_geotiff_bytes(
                    f"{STEP_ID}:{result.run_dir.name}:m:{idx}", da_m
                ),
                file_name=f"SST_Anomalie_{str(da_m.time.values)[:7]}.tif",
                mime="image/tiff",
                key=f"{STEP_ID}:res_m_tif",
            )
        with c3:
            lazy_download_button(
                label="NetCDF (toute la période)",
                file_path=result.run_dir / anomalies.OUT_DIR_MONTHLY / anomalies.NC_MONTHLY,
                download_name="SST_Anomalies_mensuelles.nc",
                mime="application/x-netcdf",
                key=f"{STEP_ID}:res_m_nc",
            )

    with sub_tabs[1]:
        a = result.annual
        years = a.year.values.tolist()
        if not years:
            st.warning("Aucune année à afficher (le calcul n'a produit aucune sortie annuelle).")
            return
        y = st.selectbox(
            "Année à visualiser",
            years,
            index=0,
            key=f"{STEP_ID}:res_a_year",
        )
        da_y = a.sel(year=y)
        png_y = render_raster(
            da_y,
            title=f"Anomalie SST annuelle — {y}",
            cbar_label="ΔSST (°C)",
            **anomaly_kwargs(),
        )
        c1, c2, c3 = st.columns(3)
        with c1:
            if png_y is not None:
                st.download_button(
                    "PNG",
                    data=png_y,
                    file_name=f"anomalie_annuelle_{y}.png",
                    mime="image/png",
                    key=f"{STEP_ID}:res_a_png",
                )
        with c2:
            st.download_button(
                "GeoTIFF",
                data=cached_geotiff_bytes(
                    f"{STEP_ID}:{result.run_dir.name}:a:{y}", da_y
                ),
                file_name=f"SST_Anomalie_{y}.tif",
                mime="image/tiff",
                key=f"{STEP_ID}:res_a_tif",
            )
        with c3:
            lazy_download_button(
                label="NetCDF annuel (toutes années)",
                file_path=result.run_dir / anomalies.OUT_DIR_ANNUAL / anomalies.NC_ANNUAL,
                download_name="SST_Anomalies_annuelles.nc",
                mime="application/x-netcdf",
                key=f"{STEP_ID}:res_a_nc",
            )


# ─── SPEC exportée ──────────────────────────────────────────────────────────

SPEC = StepSpec(
    step_id=STEP_ID,
    title="Anomalies SST mensuelles et annuelles",
    method_latex=r"\text{Anomalie}(t) = \text{SST}(t) - \text{Climato}\bigl(\text{mois}(t)\bigr)",
    method_blurb=(
        "Pour chaque pas de temps `t`, on retranche pixel-par-pixel la "
        "climatologie du mois calendaire correspondant. L'agrégation "
        "annuelle est une **moyenne pondérée par le nombre de jours** de "
        "chaque mois, ce qui évite que février pèse autant que juillet."
    ),
    needs_upstream=("climatology",),
    canonical_artifact_dirs={"climatology": PRECOMPUTED_DIRS["climatologie"]},
    build_checks=_build_checks,
    render_inputs_preview=_render_inputs,
    render_intermediate=_render_intermediate,
    compute=_compute,
    render_result=_render_result,
    restore_from_disk=_restore_from_disk,
)
