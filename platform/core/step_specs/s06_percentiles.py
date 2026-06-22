"""StepSpecs #6 (percentiles SST) et #7 (percentiles anomalies).

Factory partagée : la même mécanique pédagogique (multiselect percentiles,
toggle global/pixel pour la décomposition, 2 sélecteurs year+quantile en ④)
sert pour SST brute (#6, source dossier) et anomalies (#7, source artefact
amont).
"""

from __future__ import annotations

import io
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import matplotlib.pyplot as plt
import numpy as np
import streamlit as st
import xarray as xr

from config.defaults import PERCENTILES_DEFAULT
from config.paths import PRECOMPUTED_DIRS
from core import indicateurs
from core.colormaps import anomaly_kwargs, sst_kwargs
from core.dates import list_files_in_period, parse_filename
from core.io_sst import load_and_prepare_sst, load_stack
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
    check_climatology_compat,
    check_monthly_gaps,
    check_period_bounds,
    check_period_within_available,
    check_source_dir,
)

DataSource = Literal["sst_dir", "anomalies_upstream"]


@st.cache_data(show_spinner=False)
def _cached_load_sample(file_path: str, mtime: float) -> xr.DataArray:
    return load_and_prepare_sst(Path(file_path))


def _current_percentiles(step_id: str) -> list[int]:
    return list(
        st.session_state.get(f"{step_id}:pcts", list(PERCENTILES_DEFAULT))
    )


def _ensure_signature(values: list[int]) -> str:
    return "p" + "-".join(str(p) for p in sorted(values))


# ─── Factory ────────────────────────────────────────────────────────────────


@dataclass
class _PctResult:
    da: xr.DataArray   # (year, quantile, lat, lon)
    run_dir: Path
    step_id: str
    cbar_label: str
    cmap: str
    download_prefix: str
    nc_filename: str
    var_name: str


def _make_pct_spec(
    *,
    step_id: str,
    title: str,
    method_latex: str,
    method_blurb: str,
    data_source: DataSource,
    cbar_label: str,
    cmap: str,
    download_prefix: str,
    nc_filename: str,
    var_name: str,
    output_subdir: str,
) -> StepSpec:

    # params_signature ──────────────────────────────────────────────────────
    def _params_signature() -> str:
        return _ensure_signature(_current_percentiles(step_id))

    # build_checks ──────────────────────────────────────────────────────────
    def _build_checks(ctx: RunContext) -> list[Check]:
        checks: list[Check] = []
        if data_source == "sst_dir":
            src = ctx.sidebar.source_dir
            start, end = ctx.local_period
            checks.append(check_source_dir(src))
            checks.append(check_period_bounds(start, end))
            checks.append(
                check_period_within_available(
                    start, end, ctx.sidebar.available_period
                )
            )
            checks.append(check_monthly_gaps(src, start, end))
        else:
            # data_source == anomalies_upstream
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
            else:
                # check structurel minimal sur la DataArray amont
                checks.append(
                    Check(
                        id="anom_present",
                        level="error",
                        label="Anomalies mensuelles",
                        ok="time" in up.payload.dims,
                        detail=(
                            f"dims={tuple(up.payload.dims)} · "
                            f"shape={tuple(up.payload.shape)}"
                        ),
                    )
                )
        # Sanity sur la liste de percentiles
        pcts = _current_percentiles(step_id)
        checks.append(
            Check(
                id="pcts_nonempty",
                level="error",
                label="Percentiles à calculer",
                ok=bool(pcts),
                detail=", ".join(f"P{p:02d}" for p in sorted(pcts))
                if pcts
                else "Liste vide.",
            )
        )
        return checks

    # render_inputs (carte ①) ───────────────────────────────────────────────
    def _render_inputs(ctx: RunContext) -> None:
        st.multiselect(
            "Percentiles à calculer (%)",
            options=[5, 10, 25, 50, 75, 90, 95],
            default=_current_percentiles(step_id),
            key=f"{step_id}:pcts",
            help="Liste des quantiles à extraire pixel-par-pixel pour chaque année.",
        )

        if data_source == "sst_dir":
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
        else:
            # Mode anomalies upstream : pas de listing fichier — on affiche un
            # résumé de l'artefact amont.
            up = ctx.upstream.get("monthly_anomalies")
            if up is not None and up.payload is not None:
                t = up.payload.time.values
                st.markdown(
                    f"**Anomalies mensuelles en entrée :** {len(t)} pas de "
                    f"temps de `{str(t[0])[:7]}` à `{str(t[-1])[:7]}`, "
                    f"grille {up.payload.sizes.get('lat', '?')}×{up.payload.sizes.get('lon', '?')}."
                )

    # Helper : cube SST par année selon la source de données ─────────────────
    def _fetch_year_cube(ctx: RunContext, year: int) -> xr.DataArray | None:
        if data_source == "sst_dir":
            src = ctx.sidebar.source_dir
            start, end = ctx.local_period
            files = list_files_in_period(src, start, end)
            files_y = [
                f for f in files
                if (p := parse_filename(f.name)) is not None and p[0] == year
            ]
            if not files_y:
                return None
            try:
                return load_stack(files_y)
            except Exception:
                return None
        up = ctx.upstream.get("monthly_anomalies")
        if up is None or up.payload is None:
            return None
        return up.payload.sel(time=up.payload.time.dt.year == year)

    # Helper : années disponibles ───────────────────────────────────────────
    def _years_available(ctx: RunContext) -> list[int]:
        if data_source == "sst_dir":
            src = ctx.sidebar.source_dir
            start, end = ctx.local_period
            try:
                files = list_files_in_period(src, start, end)
            except Exception:
                return []
            years: set[int] = set()
            for f in files:
                parsed = parse_filename(f.name)
                if parsed is not None:
                    years.add(parsed[0])
            return sorted(years)
        up = ctx.upstream.get("monthly_anomalies")
        if up is None or up.payload is None:
            return []
        return sorted(set(up.payload.time.dt.year.values.tolist()))

    # render_intermediate (carte ③) ─────────────────────────────────────────
    def _render_intermediate(ctx: RunContext) -> None:
        pcts = _current_percentiles(step_id)
        if not pcts:
            st.info("Sélectionnez au moins un percentile dans la carte ①.")
            return

        years = _years_available(ctx)
        if not years:
            st.info("Aucune année exploitable pour l'intermédiaire.")
            return

        mode = st.radio(
            "Mode d'illustration",
            options=["Distribution annuelle (global)", "Pixel précis"],
            horizontal=True,
            key=f"{step_id}:itm_mode",
            help=(
                "Global : histogramme de toutes les valeurs SST de l'année. "
                "Pixel : 12 valeurs mensuelles à un point lat/lon donné."
            ),
        )

        c_yr, _ = st.columns([1, 2])
        with c_yr:
            year = st.selectbox(
                "Année",
                years,
                index=0,
                key=f"{step_id}:itm_year",
            )

        cube = _fetch_year_cube(ctx, int(year))
        if cube is None:
            st.warning(f"Données introuvables pour l'année {year}.")
            return

        if mode.startswith("Pixel"):
            lat_min = float(cube.lat.min().values)
            lat_max = float(cube.lat.max().values)
            lon_min = float(cube.lon.min().values)
            lon_max = float(cube.lon.max().values)
            c1, c2 = st.columns(2)
            with c1:
                lat = st.number_input(
                    "Latitude",
                    min_value=lat_min,
                    max_value=lat_max,
                    value=(lat_min + lat_max) / 2,
                    step=0.1,
                    key=f"{step_id}:itm_lat",
                )
            with c2:
                lon = st.number_input(
                    "Longitude",
                    min_value=lon_min,
                    max_value=lon_max,
                    value=(lon_min + lon_max) / 2,
                    step=0.1,
                    key=f"{step_id}:itm_lon",
                )
            try:
                series = cube.sel(lat=lat, lon=lon, method="nearest").values
            except Exception as e:  # noqa: BLE001
                st.warning(f"Extraction impossible : {e}")
                return
            series = np.asarray(series, dtype=float)
            valid = series[~np.isnan(series)]
            if valid.size == 0:
                st.warning(
                    "Ce pixel est NaN sur toute l'année (terre / masque). "
                    "Choisissez un point océan."
                )
                return
            sorted_vals = np.sort(valid)
            quantiles = np.percentile(valid, pcts)
            fig, ax = plt.subplots(figsize=(7, 3.6))
            ax.bar(range(1, len(sorted_vals) + 1), sorted_vals, color="#0EA5E9")
            for q, p in zip(quantiles, pcts):
                ax.axhline(q, ls="--", lw=1.4, label=f"P{p:02d} = {q:.2f}")
            ax.set_xlabel("Mois (triés par valeur croissante)")
            ax.set_ylabel(cbar_label)
            ax.set_title(
                f"{len(valid)} valeurs mensuelles — pixel ({lat:.2f}, {lon:.2f}) "
                f"année {year}"
            )
            ax.legend(loc="upper left", fontsize=8)
            ax.grid(True, alpha=0.3)
            buf = io.BytesIO()
            fig.savefig(buf, format="png", dpi=110, bbox_inches="tight")
            plt.close(fig)
            st.image(buf.getvalue(), width="stretch")
            st.caption(
                "Chaque mois fournit une valeur ; les percentiles découpent "
                f"cette distribution. La même opération se fait sur **chaque pixel** "
                "pour produire le résultat raster."
            )
        else:
            values = cube.values.ravel()
            values = values[~np.isnan(values)]
            if values.size == 0:
                st.warning("Aucune valeur valide cette année-là.")
                return
            quantiles = np.percentile(values, pcts)
            fig, ax = plt.subplots(figsize=(7, 3.6))
            ax.hist(values, bins=80, color="#0EA5E9", alpha=0.85)
            for q, p in zip(quantiles, pcts):
                ax.axvline(q, ls="--", lw=1.4, label=f"P{p:02d} = {q:.2f}")
            ax.set_xlabel(cbar_label)
            ax.set_ylabel("Nombre de pixels-mois")
            ax.set_title(
                f"Distribution globale {year} ({len(values):,} pixels-mois)"
            )
            ax.legend(loc="upper right", fontsize=8)
            ax.grid(True, alpha=0.3)
            buf = io.BytesIO()
            fig.savefig(buf, format="png", dpi=110, bbox_inches="tight")
            plt.close(fig)
            st.image(buf.getvalue(), width="stretch")
            st.caption(
                "Mode global : on agrège **espace + temps** pour visualiser la "
                "distribution. Le calcul réel se fait **pixel-par-pixel** (cf. "
                "mode Pixel) — c'est juste une vue d'ensemble."
            )

    # compute ───────────────────────────────────────────────────────────────
    def _compute(ctx: RunContext) -> _PctResult:
        pcts = _current_percentiles(step_id)
        run_out = new_run_dir_with_hash(
            step_id, ctx.hash() + f"_{_params_signature()}"
        )
        start, end = ctx.local_period
        with st.status(f"Calcul — {title.lower()}…", expanded=True) as status:
            bar = st.progress(0.0)

            def _cb(p: float, msg: str) -> None:
                bar.progress(min(max(p, 0.0), 1.0), text=msg)

            if data_source == "sst_dir":
                da = indicateurs.compute_annual_percentiles_sst(
                    source_dir=ctx.sidebar.source_dir,
                    output_dir=run_out,
                    period_start=start,
                    period_end=end,
                    percentiles=pcts,
                    progress=_cb,
                )
            else:
                up = ctx.upstream.get("monthly_anomalies")
                if up is None or up.payload is None:
                    raise RuntimeError(
                        "Anomalies mensuelles indispensables au calcul."
                    )
                da = indicateurs.compute_annual_percentiles_anomalies(
                    monthly_anomalies=up.payload,
                    output_dir=run_out,
                    percentiles=pcts,
                    progress=_cb,
                )
            status.update(label=f"{title} terminé.", state="complete")

        return _PctResult(
            da=da,
            run_dir=run_out,
            step_id=step_id,
            cbar_label=cbar_label,
            cmap=cmap,
            download_prefix=download_prefix,
            nc_filename=nc_filename,
            var_name=var_name,
        )

    # restore_from_disk ─────────────────────────────────────────────────────
    def _restore_from_disk(run_dir: Path, ctx: RunContext) -> _PctResult | None:
        nc_path = run_dir / output_subdir / nc_filename
        if not nc_path.is_file():
            # Run encore en cours OU partiel : on ne restaure pas, mais on ne
            # lève pas non plus — le runner traitera `None` comme « pas de
            # résultat précédent disponible ».
            return None
        ds = xr.open_dataset(nc_path)
        da = (
            ds[var_name]
            if var_name in ds.data_vars
            else next(iter(ds.data_vars.values()))
        )
        return _PctResult(
            da=da,
            run_dir=run_dir,
            step_id=step_id,
            cbar_label=cbar_label,
            cmap=cmap,
            download_prefix=download_prefix,
            nc_filename=nc_filename,
            var_name=var_name,
        )

    # render_result (carte ④) ────────────────────────────────────────────────
    def _render_result(result: _PctResult, ctx: RunContext) -> None:
        years = result.da.year.values.tolist()
        if not years:
            st.warning("Aucune année dans le résultat.")
            return
        c1, c2 = st.columns(2)
        with c1:
            y = st.selectbox(
                "Année",
                years,
                index=0,
                key=f"{step_id}:res_year",
            )
        with c2:
            quantiles = result.da.coords["quantile"].values.tolist()
            q = st.selectbox(
                "Percentile",
                quantiles,
                format_func=lambda v: f"P{int(round(v * 100)):02d}",
                key=f"{step_id}:res_q",
            )
        da = result.da.sel(year=y, quantile=q)
        # Palette QGIS dédiée : SST absolue vs anomalies divergentes.
        render_kwargs = (
            sst_kwargs() if data_source == "sst_dir" else anomaly_kwargs()
        )
        png = render_raster(
            da,
            title=f"{title} — P{int(round(q * 100)):02d} — {y}",
            cbar_label=result.cbar_label,
            **render_kwargs,
        )
        c1, c2, c3 = st.columns(3)
        with c1:
            if png is not None:
                st.download_button(
                    "PNG",
                    data=png,
                    file_name=f"{result.download_prefix}_P{int(round(q * 100)):02d}_{y}.png",
                    mime="image/png",
                    key=f"{step_id}:res_png",
                )
        with c2:
            st.download_button(
                "GeoTIFF",
                data=cached_geotiff_bytes(
                    f"{step_id}:{result.run_dir.name}:{y}:{q:.3f}", da
                ),
                file_name=f"{result.download_prefix}_P{int(round(q * 100)):02d}_{y}.tif",
                mime="image/tiff",
                key=f"{step_id}:res_tif",
            )
        with c3:
            st.download_button(
                "NetCDF (toutes années × percentiles)",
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
        needs_upstream=(
            () if data_source == "sst_dir" else ("monthly_anomalies",)
        ),
        canonical_artifact_dirs=(
            {}
            if data_source == "sst_dir"
            else {
                "monthly_anomalies": PRECOMPUTED_DIRS["anomalies_mensuelles"]
            }
        ),
        period_granularity="year",
        build_checks=_build_checks,
        render_inputs_preview=_render_inputs,
        render_intermediate=_render_intermediate,
        compute=_compute,
        render_result=_render_result,
        restore_from_disk=_restore_from_disk,
        params_signature=_params_signature,
    )


# ─── Instances exportées ────────────────────────────────────────────────────

SPEC_PCT_SST = _make_pct_spec(
    step_id="S06_pct_sst",
    title="Percentiles annuels SST",
    method_latex=(
        r"P_k(y, p) = \text{quantile}_k\bigl(\{\text{SST}(t, p) : t \in y\}\bigr)"
    ),
    method_blurb=(
        "Pour chaque année `y` et chaque pixel `p`, on calcule les quantiles "
        "des `≤ 12` valeurs mensuelles SST disponibles. **P10** = un seuil "
        "« mois froid », **P50** = médiane, **P90** = mois chaud. "
        "Les années avec < 2 mois valides sont masquées."
    ),
    data_source="sst_dir",
    cbar_label="SST (°C)",
    cmap="viridis",
    download_prefix="SST",
    nc_filename="SST_Percentiles_annuels.nc",
    var_name="sst_percentiles",
    output_subdir=indicateurs.OUT_DIR_PCT_SST,
)


SPEC_PCT_ANOM = _make_pct_spec(
    step_id="S07_pct_anom",
    title="Percentiles annuels d'anomalies SST",
    method_latex=(
        r"P_k(y, p) = \text{quantile}_k\bigl(\{\Delta\text{SST}(t, p) : t \in y\}\bigr)"
    ),
    method_blurb=(
        "Identique à #6 mais sur les **anomalies mensuelles** (`ΔSST = SST − "
        "Climato`). **P10** identifie un mois de l'année plus froid que la "
        "normale, **P90** un mois plus chaud. Utile pour caractériser des "
        "**vagues de chaleur marines** intra-annuelles."
    ),
    data_source="anomalies_upstream",
    cbar_label="ΔSST (°C)",
    cmap="RdBu_r",
    download_prefix="SST_Anomaly",
    nc_filename="SST_Anomaly_Percentiles_annuels.nc",
    var_name="sst_anomaly_percentiles",
    output_subdir=indicateurs.OUT_DIR_PCT_ANOM,
)
