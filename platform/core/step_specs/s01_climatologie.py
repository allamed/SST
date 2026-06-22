"""StepSpec de l'étape #1 — climatologie mensuelle SST.

Pas de dépendance amont. Particularité pédagogique : on expose explicitement
le choix entre **recalculer** depuis les NetCDF sources et **charger** une
climato déjà calculée (NetCDF disque), au lieu de l'auto-chargement implicite
du flux historique.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import streamlit as st
import xarray as xr

from config.paths import PRECOMPUTED_DIRS
from core import climatology
from core.dates import list_files_in_period, parse_filename
from core.persistence import new_run_dir_with_hash
from core.colormaps import sst_kwargs
from core.io_sst import load_and_prepare_sst
from core.pedagogy import (
    cached_geotiff_bytes,
    cached_netcdf_bytes,
    render_files_overview,
    render_raster,
)
from core.step_spec import RunContext, StepSpec
from core.ui_artifact import store_artifact
from core.ui_period import MOIS_FR
from core.validation import (
    Check,
    check_monthly_gaps,
    check_period_bounds,
    check_period_within_available,
    check_source_dir,
)


STEP_ID = "S01_climatologie"
CANONICAL_CLIM_DIR = PRECOMPUTED_DIRS["climatologie"]
CANONICAL_CLIM_NC = CANONICAL_CLIM_DIR / climatology.NC_FILENAME

SOURCE_RECOMPUTE = "Recalculer depuis les NetCDF SST"
SOURCE_LOAD = "Charger un NetCDF de climatologie déjà calculé"


@st.cache_data(show_spinner=False)
def _cached_load_sample(file_path: str, mtime: float) -> xr.DataArray:
    return load_and_prepare_sst(Path(file_path))


@st.cache_data(show_spinner=False)
def _cached_nc_bytes_from_path(file_path: str, mtime: float) -> bytes:
    """Lit le NetCDF disque une seule fois (cache invalidé sur mtime)."""
    return Path(file_path).read_bytes()


# ─── check spécifique : ≥ 12 mois couvrant toutes les saisons ───────────────

def _check_climato_coverage(src_dir: Path, start, end) -> Check:
    """Warning si la période ne couvre pas les 12 mois calendaires.

    Une climato représentative a besoin d'au moins une valeur par mois
    calendaire — sinon le mois absent sera NaN.
    """
    p = Path(src_dir)
    if not p.is_dir():
        return Check(
            id="climato_coverage",
            level="warning",
            label="Représentativité (12 mois)",
            ok=False,
            detail="Source indisponible.",
        )
    files = list_files_in_period(p, start, end)
    months_present: set[int] = set()
    for f in files:
        parsed = parse_filename(f.name)
        if parsed is not None:
            months_present.add(parsed[1])
    missing = sorted(set(range(1, 13)) - months_present)
    if not missing:
        return Check(
            id="climato_coverage",
            level="warning",
            label="Représentativité (12 mois)",
            ok=True,
            detail="Tous les mois calendaires sont représentés.",
        )
    return Check(
        id="climato_coverage",
        level="warning",
        label="Représentativité (12 mois)",
        ok=False,
        detail=(
            "Mois absents de la période : "
            + ", ".join(f"{m:02d}" for m in missing)
            + " — la climato sera NaN pour ces mois."
        ),
    )


# ─── build_checks ────────────────────────────────────────────────────────────

def _build_checks(ctx: RunContext) -> list[Check]:
    src = ctx.sidebar.source_dir
    start, end = ctx.local_period
    available = ctx.sidebar.available_period
    return [
        check_source_dir(src),
        check_period_bounds(start, end),
        check_period_within_available(start, end, available),
        check_monthly_gaps(src, start, end),
        _check_climato_coverage(src, start, end),
    ]


# ─── render_inputs_preview (carte ①) ────────────────────────────────────────

def _render_inputs(ctx: RunContext) -> None:
    # Choix « Recalculer » / « Charger » exposé en haut de la carte ①.
    has_canonical = CANONICAL_CLIM_NC.is_file()
    options = [SOURCE_RECOMPUTE]
    if has_canonical:
        options.insert(0, SOURCE_LOAD)

    source = st.radio(
        "Source de la climatologie",
        options=options,
        index=0,
        key=f"{STEP_ID}:source_choice",
        help=(
            "Recalculer relance la moyenne mois-par-mois sur la période choisie. "
            "Charger lit le NetCDF déjà sauvegardé dans "
            f"`{CANONICAL_CLIM_DIR.name}/`."
        ),
        horizontal=True,
    )

    if source == SOURCE_LOAD:
        st.success(
            f"Climatologie sera chargée depuis "
            f"`{CANONICAL_CLIM_DIR.name}/{climatology.NC_FILENAME}`."
        )
        return

    # Mode recalcul : on liste les fichiers retenus + aperçu d'un échantillon.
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
    # Si la source est « Charger », il n'y a pas de calcul à illustrer.
    source = st.session_state.get(f"{STEP_ID}:source_choice", SOURCE_RECOMPUTE)
    if source == SOURCE_LOAD:
        st.info(
            "Mode « Charger » : pas d'étape intermédiaire à illustrer "
            "(la climato est lue telle quelle depuis le NetCDF)."
        )
        return

    src = ctx.sidebar.source_dir
    start, end = ctx.local_period
    files = list_files_in_period(src, start, end)
    if not files:
        st.info("Aucun fichier sur cette période.")
        return

    st.markdown(
        "**Pour chaque mois calendaire M (1..12), la climato est la moyenne "
        "pixel-à-pixel de toutes les cartes SST où mois(t) = M.** "
        "Choisissez un mois pour voir 3 exemples concrets qui seront moyennés."
    )

    month = st.select_slider(
        "Mois calendaire à explorer",
        options=list(range(1, 13)),
        value=1,
        format_func=lambda m: f"{m:02d} — {MOIS_FR[m]}",
        key=f"{STEP_ID}:explore_month",
    )

    # Filtre les fichiers du mois M
    files_m: list[Path] = []
    for f in files:
        parsed = parse_filename(f.name)
        if parsed is not None and parsed[1] == month:
            files_m.append(f)

    if not files_m:
        st.warning(
            f"Aucun fichier ne correspond au mois {month:02d} sur la période. "
            "Élargissez la période ou choisissez un autre mois."
        )
        return

    st.markdown(
        f"**{len(files_m)} cartes** du mois {month:02d} seront moyennées "
        f"(1985-{month:02d}, 1986-{month:02d}, …)."
    )

    # 3 exemples : 1er, milieu, dernier
    if len(files_m) >= 3:
        sample_files = [files_m[0], files_m[len(files_m) // 2], files_m[-1]]
    else:
        sample_files = files_m

    cols = st.columns(len(sample_files))
    for col, f in zip(cols, sample_files):
        with col:
            try:
                da = _cached_load_sample(str(f), f.stat().st_mtime)
                st.markdown(f"**{f.name}**")
                render_raster(da, title="", cbar_label="°C", **sst_kwargs())
            except Exception as e:  # noqa: BLE001
                st.warning(f"Aperçu {f.name} : {e}")

    st.markdown(
        "↓ moyenne pixel-par-pixel → "
        f"**climato(mois {month:02d})**, visible dans la carte ④ après calcul."
    )


# ─── compute (bouton « Lancer le calcul ») ──────────────────────────────────

@dataclass
class _ClimResult:
    clim: xr.DataArray
    nc_path: Path
    source: str  # "recalculée" | "chargée"


def _compute(ctx: RunContext) -> _ClimResult:
    source = st.session_state.get(f"{STEP_ID}:source_choice", SOURCE_RECOMPUTE)

    if source == SOURCE_LOAD:
        clim = climatology.load_precomputed_climatology(CANONICAL_CLIM_DIR)
        store_artifact("climatology", clim)
        # Compat legacy : la page 1 utilise ces clés pour transmettre la clim.
        st.session_state["climatology_da"] = clim
        st.session_state["climatology_path"] = str(CANONICAL_CLIM_NC)
        return _ClimResult(clim=clim, nc_path=CANONICAL_CLIM_NC, source="chargée")

    run_out = new_run_dir_with_hash(STEP_ID, ctx.hash())
    start, end = ctx.local_period

    with st.status("Calcul de la climatologie mensuelle…", expanded=True) as status:
        bar = st.progress(0.0)

        def _cb(p: float, msg: str) -> None:
            bar.progress(min(max(p, 0.0), 1.0), text=msg)

        clim = climatology.compute_monthly_climatology(
            source_dir=ctx.sidebar.source_dir,
            output_dir=run_out,
            period_start=start,
            period_end=end,
            progress=_cb,
        )
        status.update(label="Climatologie générée.", state="complete")

    nc_path = run_out / climatology.OUT_DIRNAME / climatology.NC_FILENAME
    store_artifact("climatology", clim)
    st.session_state["climatology_da"] = clim
    st.session_state["climatology_path"] = str(nc_path)

    return _ClimResult(clim=clim, nc_path=nc_path, source="recalculée")


# ─── restore_from_disk (auto-restauration après refresh) ───────────────────

def _restore_from_disk(run_dir: Path, ctx: RunContext) -> _ClimResult:
    nc_path = run_dir / climatology.OUT_DIRNAME / climatology.NC_FILENAME
    clim = climatology.load_precomputed_climatology(nc_path.parent)
    # On stocke aussi en compat legacy (pages non encore migrées).
    st.session_state["climatology_da"] = clim
    st.session_state["climatology_path"] = str(nc_path)
    return _ClimResult(clim=clim, nc_path=nc_path, source="restaurée du disque")


# ─── render_result (carte ④) ────────────────────────────────────────────────

def _render_result(result: _ClimResult, ctx: RunContext) -> None:
    st.caption(
        f"Climatologie {result.source} — fichier : `{result.nc_path.name}`"
    )
    month = st.select_slider(
        "Mois à visualiser",
        options=list(range(1, 13)),
        value=1,
        format_func=lambda m: f"{m:02d} — {MOIS_FR[m]}",
        key=f"{STEP_ID}:res_month",
    )
    da = result.clim.sel(month=month)
    png = render_raster(
        da,
        title=f"Climatologie SST — mois {month:02d}",
        cbar_label="SST (°C)",
        **sst_kwargs(),
    )

    c1, c2, c3 = st.columns(3)
    with c1:
        if png is not None:
            st.download_button(
                "PNG (mois courant)",
                data=png,
                file_name=f"climatologie_M{month:02d}.png",
                mime="image/png",
                key=f"{STEP_ID}:res_png",
            )
    with c2:
        st.download_button(
            "GeoTIFF (mois courant)",
            data=cached_geotiff_bytes(
                f"{STEP_ID}:{result.nc_path.name}:{month}", da
            ),
            file_name=f"SST_Climatologie_M{month:02d}.tif",
            mime="image/tiff",
            key=f"{STEP_ID}:res_tif",
        )
    with c3:
        if result.nc_path.is_file():
            st.download_button(
                "NetCDF complet (12 mois)",
                data=_cached_nc_bytes_from_path(
                    str(result.nc_path), result.nc_path.stat().st_mtime
                ),
                file_name=climatology.NC_FILENAME,
                mime="application/x-netcdf",
                key=f"{STEP_ID}:res_nc",
            )
        else:
            st.download_button(
                "NetCDF complet (12 mois)",
                data=cached_netcdf_bytes(
                    f"{STEP_ID}:clim:all", result.clim
                ),
                file_name=climatology.NC_FILENAME,
                mime="application/x-netcdf",
                key=f"{STEP_ID}:res_nc",
            )


# ─── SPEC exportée ──────────────────────────────────────────────────────────

SPEC = StepSpec(
    step_id=STEP_ID,
    title="Climatologie mensuelle SST",
    method_latex=(
        r"\text{Climato}(m) = \frac{1}{N_m} \sum_{t\,:\,\text{mois}(t)=m} "
        r"\text{SST}(t)"
    ),
    method_blurb=(
        "Pour chaque mois calendaire `m` ∈ {1..12}, la climato est la "
        "**moyenne pixel-à-pixel** de toutes les cartes SST `t` dont le mois "
        "correspond. Avec 40 années de données, chaque pixel de la climato "
        "de janvier est obtenu en moyennant 40 cartes (un janvier par année)."
    ),
    needs_upstream=(),
    canonical_artifact_dirs={},
    build_checks=_build_checks,
    render_inputs_preview=_render_inputs,
    render_intermediate=_render_intermediate,
    compute=_compute,
    render_result=_render_result,
    restore_from_disk=_restore_from_disk,
)
