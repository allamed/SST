"""StepSpec #5 — fréquence annuelle de dépassement d'un seuil thermique.

Spécificité : un input scalaire (le seuil °C) dans la carte ①, qui doit
contribuer au hash du contexte pour invalider correctement le cache.
Intermédiaire : 12 masques binaires (SST > seuil) d'une année choisie + la
fraction résultante.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import streamlit as st
import xarray as xr

from config.defaults import SEUIL_THERMIQUE_DEFAULT
from core import indicateurs
from core.colormaps import sst_kwargs
from core.dates import list_files_in_period, parse_filename
from core.io_sst import load_and_prepare_sst
from core.pedagogy import (
    cached_geotiff_bytes,
    cached_netcdf_bytes,
    render_files_overview,
    render_raster,
)
from core.persistence import new_run_dir_with_hash
from core.step_spec import RunContext, StepSpec
from core.validation import (
    Check,
    check_monthly_gaps,
    check_period_bounds,
    check_period_within_available,
    check_source_dir,
)


STEP_ID = "S05_frequence"
THRESHOLD_KEY = f"{STEP_ID}:threshold"


@st.cache_data(show_spinner=False)
def _cached_load_sample(file_path: str, mtime: float) -> xr.DataArray:
    return load_and_prepare_sst(Path(file_path))


def _current_threshold() -> float:
    return float(st.session_state.get(THRESHOLD_KEY, SEUIL_THERMIQUE_DEFAULT))


# ─── params_signature ───────────────────────────────────────────────────────

def _params_signature() -> str:
    return f"t{_current_threshold():g}"


# ─── build_checks ───────────────────────────────────────────────────────────

def _build_checks(ctx: RunContext) -> list[Check]:
    src = ctx.sidebar.source_dir
    start, end = ctx.local_period
    return [
        check_source_dir(src),
        check_period_bounds(start, end),
        check_period_within_available(start, end, ctx.sidebar.available_period),
        check_monthly_gaps(src, start, end),
    ]


# ─── render_inputs (carte ①) ────────────────────────────────────────────────

def _render_inputs(ctx: RunContext) -> None:
    st.number_input(
        "Seuil thermique (°C)",
        min_value=-2.0,
        max_value=40.0,
        value=float(st.session_state.get(THRESHOLD_KEY, SEUIL_THERMIQUE_DEFAULT)),
        step=0.5,
        key=THRESHOLD_KEY,
        help=(
            "Le seuil est appliqué pixel-par-pixel : on compte combien de mois "
            "dans l'année dépassent cette valeur."
        ),
    )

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
                f = files[0]
                sample = _cached_load_sample(str(f), f.stat().st_mtime)
                render_raster(
                    sample,
                    title=f"SST — {f.name}",
                    cbar_label="SST (°C)",
                    **sst_kwargs(),
                )
            except Exception as e:  # noqa: BLE001
                st.warning(f"Aperçu indisponible : {e}")


# ─── render_intermediate (carte ③) ──────────────────────────────────────────

def _render_intermediate(ctx: RunContext) -> None:
    src = ctx.sidebar.source_dir
    start, end = ctx.local_period
    files = list_files_in_period(src, start, end)
    if not files:
        st.info("Aucun fichier sur cette période.")
        return

    by_year: dict[int, list[Path]] = {}
    for f in files:
        parsed = parse_filename(f.name)
        if parsed is not None:
            by_year.setdefault(parsed[0], []).append(f)
    years_avail = sorted(by_year.keys())
    if not years_avail:
        st.info("Aucune année identifiée dans les noms de fichiers.")
        return

    threshold = _current_threshold()
    st.markdown(
        f"**Pour chaque mois de l'année Y, on regarde si la SST dépasse "
        f"`{threshold:g} °C`** (carte binaire vrai/faux). La **fraction "
        f"annuelle** est la moyenne pixel-par-pixel de ces 12 masques."
    )

    y = st.slider(
        "Année à explorer",
        min_value=years_avail[0],
        max_value=years_avail[-1],
        value=years_avail[0],
        key=f"{STEP_ID}:explore_year",
    )
    files_y = sorted(by_year.get(y, []), key=lambda p: parse_filename(p.name)[1])
    if not files_y:
        st.warning(f"Aucun fichier pour l'année {y}.")
        return

    st.caption(
        f"{len(files_y)} masques (SST > {threshold:g} °C) pour {y}, "
        "puis leur moyenne pixel-par-pixel = fraction."
    )

    # Grille 3×4 (ou autant que de mois disponibles)
    n_per_row = 4
    rows = (len(files_y) + n_per_row - 1) // n_per_row
    for r in range(rows):
        batch = files_y[r * n_per_row : (r + 1) * n_per_row]
        cols = st.columns(n_per_row)
        for col, f in zip(cols, batch):
            with col:
                try:
                    sst = _cached_load_sample(str(f), f.stat().st_mtime)
                    mask = (sst > threshold).astype("float32")
                    parsed = parse_filename(f.name)
                    m_label = f"{parsed[1]:02d}" if parsed else "?"
                    st.markdown(f"**{y}-{m_label}**")
                    render_raster(
                        mask,
                        title=f"SST > {threshold:g} °C",
                        cbar_label="",
                        cmap="Greens",
                        vmin=0,
                        vmax=1,
                        dpi=70,
                    )
                except Exception as e:  # noqa: BLE001
                    st.warning(f"{f.name} : {e}")

    st.markdown(
        f"↓ moyenne pixel-par-pixel → **fraction({y})** (la carte ④ affiche "
        "ce résultat pour toutes les années)."
    )


# ─── compute ────────────────────────────────────────────────────────────────

@dataclass
class _FreqResult:
    da: xr.DataArray   # (year, lat, lon)
    threshold: float
    run_dir: Path


def _compute(ctx: RunContext) -> _FreqResult:
    threshold = _current_threshold()
    run_out = new_run_dir_with_hash(STEP_ID, ctx.hash() + f"_{_params_signature()}")
    start, end = ctx.local_period
    with st.status("Calcul de la fréquence annuelle…", expanded=True) as status:
        bar = st.progress(0.0)

        def _cb(p: float, msg: str) -> None:
            bar.progress(min(max(p, 0.0), 1.0), text=msg)

        da = indicateurs.compute_annual_frequency(
            source_dir=ctx.sidebar.source_dir,
            output_dir=run_out,
            period_start=start,
            period_end=end,
            threshold=threshold,
            progress=_cb,
        )
        status.update(label="Fréquence terminée.", state="complete")
    return _FreqResult(da=da, threshold=threshold, run_dir=run_out)


# ─── restore_from_disk ──────────────────────────────────────────────────────

def _restore_from_disk(run_dir: Path, ctx: RunContext) -> _FreqResult:
    out_dir = run_dir / indicateurs.OUT_DIR_FREQ
    candidates = sorted(out_dir.glob("SST_Frequence_annuelle_gt_*.nc"))
    if not candidates:
        raise FileNotFoundError(f"Aucun NetCDF de fréquence dans {out_dir}.")
    nc = candidates[0]
    ds = xr.open_dataset(nc)
    da = ds["sst_frequency"] if "sst_frequency" in ds.data_vars else next(iter(ds.data_vars.values()))
    return _FreqResult(da=da, threshold=_current_threshold(), run_dir=run_dir)


# ─── render_result (carte ④) ────────────────────────────────────────────────

def _render_result(result: _FreqResult, ctx: RunContext) -> None:
    years = result.da.year.values.tolist()
    if not years:
        st.warning("Aucune année dans le résultat.")
        return
    y = st.selectbox(
        "Année à visualiser",
        years,
        index=0,
        key=f"{STEP_ID}:res_year",
    )
    da = result.da.sel(year=y)

    # Diagnostic — utile quand l'utilisateur place un seuil élevé : il peut
    # voir tout de suite si la carte est presque vide parce que la SST n'a
    # presque jamais dépassé le seuil cette année-là.
    import numpy as np
    valid = da.values[~np.isnan(da.values)]
    if valid.size:
        mn, mx = float(valid.min()), float(valid.max())
        nz = int((valid > 0).sum())
        st.caption(
            f"Diagnostic : fraction observée ∈ [{mn:.3f} ; {mx:.3f}] · "
            f"{nz:,} pixel(s) > 0 sur {valid.size:,}. "
            + ("⚠️ Seuil très restrictif pour cette année — la carte va paraître très claire."
               if mx < 0.1 else "")
        )

    png = render_raster(
        da,
        title=f"Fréquence SST > {result.threshold:g} °C — {y}",
        cbar_label="Fraction d'année",
        # YlOrRd : 0 → jaune pâle (visible, pas pure blanc), 1 → rouge foncé.
        # vmax laissé auto-scalé (= data max) pour exploiter toute la dynamique
        # même quand la fréquence reste basse (ex. 0–0.3 plutôt que 0–1).
        cmap="YlOrRd",
        vmin=0,
    )
    c1, c2, c3 = st.columns(3)
    with c1:
        if png is not None:
            st.download_button(
                "PNG",
                data=png,
                file_name=f"frequence_{result.threshold:g}C_{y}.png",
                mime="image/png",
                key=f"{STEP_ID}:res_png",
            )
    with c2:
        st.download_button(
            "GeoTIFF",
            data=cached_geotiff_bytes(
                f"{STEP_ID}:{result.run_dir.name}:{y}", da
            ),
            file_name=f"SST_Frequence_gt_{result.threshold:g}C_{y}.tif",
            mime="image/tiff",
            key=f"{STEP_ID}:res_tif",
        )
    with c3:
        st.download_button(
            "NetCDF (toutes années)",
            data=cached_netcdf_bytes(
                f"{STEP_ID}:{result.run_dir.name}:all", result.da
            ),
            file_name=f"SST_Frequence_annuelle_gt_{result.threshold:g}C.nc",
            mime="application/x-netcdf",
            key=f"{STEP_ID}:res_nc",
        )


# ─── SPEC exportée ──────────────────────────────────────────────────────────

SPEC = StepSpec(
    step_id=STEP_ID,
    title="Fréquence annuelle de dépassement d'un seuil",
    method_latex=(
        r"f(y, p) = \frac{\#\{t \in y : \text{SST}(t, p) > \tau\}}{N_y}"
    ),
    method_blurb=(
        "Pour chaque pixel `p` et chaque année `y`, on compte combien de mois "
        "ont une SST strictement supérieure au **seuil `τ`** que tu as choisi, "
        "divisé par le nombre total de mois valides de l'année. **0** = jamais "
        "dépassé ; **1** = dépassé toute l'année."
    ),
    needs_upstream=(),
    canonical_artifact_dirs={},
    period_granularity="year",
    build_checks=_build_checks,
    render_inputs_preview=_render_inputs,
    render_intermediate=_render_intermediate,
    compute=_compute,
    render_result=_render_result,
    restore_from_disk=_restore_from_disk,
    params_signature=_params_signature,
)
