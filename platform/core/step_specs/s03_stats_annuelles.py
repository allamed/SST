"""StepSpecs des étapes #3 (moyenne, écart-type) et #4 (médiane) — statistiques
annuelles SST.

Les 3 statistiques partagent la même mécanique (SST + période → DataArray
annuel) ; on les génère via une **factory** `_make_stats_spec`. Évite la
duplication entre 3 SPECs presque identiques.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import streamlit as st
import xarray as xr

from core import stats_annuelles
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
from core.validation import (
    Check,
    check_monthly_gaps,
    check_period_bounds,
    check_period_within_available,
    check_source_dir,
)


@st.cache_data(show_spinner=False)
def _cached_load_sample(file_path: str, mtime: float) -> xr.DataArray:
    return load_and_prepare_sst(Path(file_path))


# ─── Validation transverse : nombre de mois par année ──────────────────────

def _check_min_months_per_year(
    src_dir: Path, start, end, *, min_required: int, label: str
) -> Check:
    """Warning si une année a moins de `min_required` mois sur la période."""
    p = Path(src_dir)
    if not p.is_dir():
        return Check(
            id="min_months_per_year",
            level="warning",
            label=label,
            ok=False,
            detail="Source indisponible.",
        )
    files = list_files_in_period(p, start, end)
    counter: Counter[int] = Counter()
    for f in files:
        parsed = parse_filename(f.name)
        if parsed is not None:
            counter[parsed[0]] += 1
    short_years = sorted(y for y, n in counter.items() if n < min_required)
    if not short_years:
        return Check(
            id="min_months_per_year",
            level="warning",
            label=label,
            ok=True,
            detail=f"Toutes les années ont ≥ {min_required} mois.",
        )
    sample = ", ".join(str(y) for y in short_years[:6])
    extra = "" if len(short_years) <= 6 else f" (+{len(short_years) - 6} autres)"
    return Check(
        id="min_months_per_year",
        level="warning",
        label=label,
        ok=False,
        detail=(
            f"{len(short_years)} année(s) ont < {min_required} mois : {sample}{extra}."
        ),
    )


# ─── Factory ────────────────────────────────────────────────────────────────

@dataclass
class _StatResult:
    da: xr.DataArray              # dim (year, lat, lon)
    run_dir: Path
    step_id: str
    cbar_label: str
    cmap: str
    download_prefix: str
    nc_filename: str
    use_sst_palette: bool = False


def _make_stats_spec(
    *,
    step_id: str,
    title: str,
    method_latex: str,
    method_blurb: str,
    compute_fn: Callable,
    cbar_label: str,
    cmap: str,
    download_prefix: str,
    nc_filename: str,
    min_months: int,
    min_months_label: str,
    output_subdir: str,
    per_year_nc_pattern: str | None,
    combined_nc_name: str | None,
    var_name: str,
    use_sst_palette: bool = False,
) -> StepSpec:
    """Construit un StepSpec pour une statistique annuelle (mean/std/median)."""

    # build_checks ───────────────────────────────────────────────────────────
    def _build_checks(ctx: RunContext) -> list[Check]:
        src = ctx.sidebar.source_dir
        start, end = ctx.local_period
        return [
            check_source_dir(src),
            check_period_bounds(start, end),
            check_period_within_available(start, end, ctx.sidebar.available_period),
            check_monthly_gaps(src, start, end),
            _check_min_months_per_year(
                src, start, end, min_required=min_months, label=min_months_label
            ),
        ]

    # render_inputs_preview ─────────────────────────────────────────────────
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

    # render_intermediate ───────────────────────────────────────────────────
    def _render_intermediate(ctx: RunContext) -> None:
        src = ctx.sidebar.source_dir
        start, end = ctx.local_period
        files = list_files_in_period(src, start, end)
        if not files:
            st.info("Aucun fichier sur cette période.")
            return

        # Groupe les fichiers par année
        by_year: dict[int, list[Path]] = {}
        for f in files:
            parsed = parse_filename(f.name)
            if parsed is not None:
                by_year.setdefault(parsed[0], []).append(f)

        years_avail = sorted(by_year.keys())
        if not years_avail:
            st.info("Aucune année identifiée dans les noms de fichiers.")
            return

        st.markdown(
            f"**Pour chaque pixel et chaque année Y, on calcule "
            f"`{title.lower()}` sur les ≤ 12 cartes mensuelles de cette année.** "
            "Choisissez une année pour voir les cartes qui seront agrégées."
        )

        y = st.slider(
            "Année à explorer",
            min_value=years_avail[0],
            max_value=years_avail[-1],
            value=years_avail[0],
            key=f"{step_id}:explore_year",
        )
        files_y = by_year.get(y, [])
        if not files_y:
            st.warning(f"Aucun fichier pour l'année {y}.")
            return

        st.caption(
            f"{len(files_y)} cartes mensuelles pour l'année {y} "
            f"(agrégation pixel-par-pixel selon la formule de ② Méthode)."
        )

        # 3 exemples : 1er, milieu, dernier
        if len(files_y) >= 3:
            sample = [files_y[0], files_y[len(files_y) // 2], files_y[-1]]
        else:
            sample = files_y
        cols = st.columns(len(sample))
        for col, f in zip(cols, sample):
            with col:
                try:
                    da = _cached_load_sample(str(f), f.stat().st_mtime)
                    st.markdown(f"**{f.name}**")
                    render_raster(da, title="", cbar_label="°C", **sst_kwargs())
                except Exception as e:  # noqa: BLE001
                    st.warning(f"{f.name} : {e}")

    # compute ───────────────────────────────────────────────────────────────
    def _compute(ctx: RunContext) -> _StatResult:
        run_out = new_run_dir_with_hash(step_id, ctx.hash())
        start, end = ctx.local_period
        with st.status(f"Calcul — {title.lower()}…", expanded=True) as status:
            bar = st.progress(0.0)

            def _cb(p: float, msg: str) -> None:
                bar.progress(min(max(p, 0.0), 1.0), text=msg)

            da = compute_fn(
                source_dir=ctx.sidebar.source_dir,
                output_dir=run_out,
                period_start=start,
                period_end=end,
                progress=_cb,
            )
            status.update(label=f"{title} terminée.", state="complete")

        return _StatResult(
            da=da,
            run_dir=run_out,
            step_id=step_id,
            cbar_label=cbar_label,
            cmap=cmap,
            download_prefix=download_prefix,
            nc_filename=nc_filename,
            use_sst_palette=use_sst_palette,
        )

    # restore_from_disk ─────────────────────────────────────────────────────
    def _restore_from_disk(run_dir: Path, ctx: RunContext) -> _StatResult:
        out_dir = run_dir / output_subdir
        if combined_nc_name is not None and (out_dir / combined_nc_name).is_file():
            # Cas médiane : un fichier combiné déjà sur disque
            ds = xr.open_dataset(out_dir / combined_nc_name)
            da = ds[var_name] if var_name in ds.data_vars else next(iter(ds.data_vars.values()))
        elif per_year_nc_pattern is not None:
            # Cas moyenne / écart-type : un NetCDF par année à concaténer
            year_files = sorted(out_dir.glob(per_year_nc_pattern.replace("{year}", "*")))
            if not year_files:
                raise FileNotFoundError(
                    f"Aucun NetCDF trouvé dans {out_dir} (motif "
                    f"`{per_year_nc_pattern}`)."
                )
            arrays = []
            years = []
            for f in year_files:
                ds = xr.open_dataset(f)
                v = ds[var_name] if var_name in ds.data_vars else next(iter(ds.data_vars.values()))
                # Extraire l'année depuis le nom du fichier
                import re
                m = re.search(r"(\d{4})", f.name)
                if m is None:
                    continue
                year = int(m.group(1))
                arrays.append(v)
                years.append(year)
            if not arrays:
                raise FileNotFoundError("Aucune année exploitable dans le run.")
            da = xr.concat(arrays, dim="year")
            da = da.assign_coords(year=("year", years)).sortby("year")
        else:
            raise FileNotFoundError(
                "Restauration impossible : ni fichier combiné ni motif per-year."
            )
        return _StatResult(
            da=da,
            run_dir=run_dir,
            step_id=step_id,
            cbar_label=cbar_label,
            cmap=cmap,
            download_prefix=download_prefix,
            nc_filename=nc_filename,
        )

    # render_result ─────────────────────────────────────────────────────────
    def _render_result(result: _StatResult, ctx: RunContext) -> None:
        years = result.da.year.values.tolist()
        if not years:
            st.warning("Aucune année dans le résultat.")
            return
        y = st.selectbox(
            "Année à visualiser",
            years,
            index=0,
            key=f"{step_id}:res_year",
        )
        da = result.da.sel(year=y)
        render_kwargs = (
            sst_kwargs() if result.use_sst_palette else {"cmap": result.cmap}
        )
        png = render_raster(
            da,
            title=f"{title} — {y}",
            cbar_label=result.cbar_label,
            **render_kwargs,
        )
        c1, c2, c3 = st.columns(3)
        with c1:
            if png is not None:
                st.download_button(
                    "PNG",
                    data=png,
                    file_name=f"{result.download_prefix}_{y}.png",
                    mime="image/png",
                    key=f"{step_id}:res_png",
                )
        with c2:
            st.download_button(
                "GeoTIFF",
                data=cached_geotiff_bytes(
                    f"{step_id}:{result.run_dir.name}:{y}", da
                ),
                file_name=f"{result.download_prefix}_{y}.tif",
                mime="image/tiff",
                key=f"{step_id}:res_tif",
            )
        with c3:
            st.download_button(
                "NetCDF (toutes années)",
                data=cached_netcdf_bytes(
                    f"{step_id}:{result.run_dir.name}:all", result.da
                ),
                file_name=result.nc_filename,
                mime="application/x-netcdf",
                key=f"{step_id}:res_nc",
            )

    return StepSpec(
        step_id=step_id,
        title=title,
        method_latex=method_latex,
        method_blurb=method_blurb,
        needs_upstream=(),
        canonical_artifact_dirs={},
        period_granularity="year",
        build_checks=_build_checks,
        render_inputs_preview=_render_inputs,
        render_intermediate=_render_intermediate,
        compute=_compute,
        render_result=_render_result,
        restore_from_disk=_restore_from_disk,
    )


# ─── Instances exportées ────────────────────────────────────────────────────

SPEC_MEAN = _make_stats_spec(
    step_id="S03_mean",
    title="Moyenne annuelle",
    method_latex=(
        r"\bar{\text{SST}}(y) = \frac{\sum_{m=1}^{12} d_m \cdot \text{SST}(y, m)}"
        r"{\sum_{m=1}^{12} d_m}"
    ),
    method_blurb=(
        "Pour chaque année `y` et chaque pixel, **moyenne pondérée par le "
        "nombre de jours de chaque mois** `d_m` (28..31). Cette pondération "
        "évite que février pèse autant que juillet, alors qu'il compte 2 à 3 "
        "jours de moins."
    ),
    compute_fn=stats_annuelles.compute_annual_mean,
    cbar_label="SST moyenne (°C)",
    cmap="viridis",
    download_prefix="SST_moyenne",
    nc_filename="SST_Moyenne_annuelle.nc",
    min_months=1,
    min_months_label="Mois par année (moyenne)",
    output_subdir=stats_annuelles.OUT_DIR_MEAN,
    per_year_nc_pattern="SST_{year}_mean.nc",
    combined_nc_name=None,
    var_name="sst",
    use_sst_palette=True,
)


SPEC_STD = _make_stats_spec(
    step_id="S03_std",
    title="Écart-type annuel",
    method_latex=(
        r"\sigma_{\text{SST}}(y) = \sqrt{\frac{1}{N_y}\sum_{m\in y}\bigl(\text{SST}(y,m) - "
        r"\bar{\text{SST}}(y)\bigr)^{2}}"
    ),
    method_blurb=(
        "Pour chaque année `y` et chaque pixel, **écart-type des `N_y` cartes "
        "mensuelles** de l'année (non pondéré). Mesure la variabilité "
        "intra-annuelle : forts contrastes saisonniers → σ élevé, mois stables "
        "→ σ proche de 0."
    ),
    compute_fn=stats_annuelles.compute_annual_std,
    cbar_label="σ SST (°C)",
    cmap="magma",
    download_prefix="SST_STD",
    nc_filename="SST_EcartType_annuelle.nc",
    min_months=2,
    min_months_label="Mois par année (écart-type ≥ 2)",
    output_subdir=stats_annuelles.OUT_DIR_STD,
    per_year_nc_pattern="SST_{year}_STD.nc",
    combined_nc_name=None,
    var_name="sst_std",
)


SPEC_MEDIAN = _make_stats_spec(
    step_id="S04_median",
    title="Médiane annuelle",
    method_latex=(
        r"\text{med}_{\text{SST}}(y) = \text{median}\bigl(\{\text{SST}(y, m) : m\in y\}\bigr)"
    ),
    method_blurb=(
        "Pour chaque année `y` et chaque pixel, **médiane** des `N_y` cartes "
        "mensuelles. Plus robuste que la moyenne aux valeurs aberrantes "
        "(satellite manquant, scène mal corrigée…)."
    ),
    compute_fn=stats_annuelles.compute_annual_median,
    cbar_label="SST médiane (°C)",
    cmap="viridis",
    download_prefix="SST_mediane",
    nc_filename="SST_Mediane_annuelle.nc",
    min_months=1,
    min_months_label="Mois par année (médiane)",
    output_subdir=stats_annuelles.OUT_DIR_MEDIAN,
    per_year_nc_pattern=None,
    combined_nc_name="SST_Mediane_annuelle.nc",
    var_name="sst_median",
    use_sst_palette=True,
)
