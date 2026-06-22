"""Helpers UI pour la couche pédagogique (cartes ① ② ③ ④ + validation).

Pensé comme une fine couche au-dessus de Streamlit + `ui_theme.py` :
- `step_card(num, title)` ouvre un context-manager qui rend l'en-tête HTML
  stylé puis délègue le contenu à Streamlit (widgets natifs à l'intérieur).
- `render_validation_panel(report)` affiche les pastilles colorées.
- `render_raster(da, …)` rend un raster via `st.image(PNG bytes)` plutôt que
  `st.pyplot` — plus fiable quand on imbrique container/tabs sur de gros
  rasters.
"""

from __future__ import annotations

import io
from contextlib import contextmanager

import matplotlib.pyplot as plt
import streamlit as st
import xarray as xr

from core.exports import (
    dataarray_to_geotiff_bytes,
    dataarray_to_netcdf_bytes,
)
from core.validation import ValidationReport
from core.viz import raster_figure


_NUM_GLYPHS = {1: "①", 2: "②", 3: "③", 4: "④"}


@contextmanager
def step_card(num: int, title: str):
    """Context-manager qui ouvre une carte pédagogique numérotée.

    Streamlit ne permet pas d'imbriquer du HTML autour d'un bloc de widgets
    natifs ; on utilise donc `st.container(border=True)` pour le cadre et on
    injecte juste l'en-tête (numéro + titre) en HTML stylé.
    """
    container = st.container(border=True)
    with container:
        glyph = _NUM_GLYPHS.get(num, str(num))
        # Pas d'indentation : Markdown traiterait un bloc indenté comme du code.
        html = (
            f'<div style="display:flex;align-items:center;gap:0.6rem;'
            f'margin:-0.2rem 0 0.5rem 0;">'
            f'<span style="width:30px;height:30px;border-radius:50%;'
            f'background:linear-gradient(135deg,#0EA5E9,#1E40AF);'
            f"color:#FFF;font-weight:700;font-family:'Fira Code',monospace;"
            f'display:grid;place-items:center;font-size:0.9rem;flex-shrink:0;">'
            f'{num}</span>'
            f'<span style="font-weight:600;color:#0B2540;font-size:1.02rem;">'
            f'{glyph} {title}</span>'
            f'</div>'
        )
        st.markdown(html, unsafe_allow_html=True)
        yield


def render_validation_panel(report: ValidationReport) -> None:
    """Rend la liste des checks sous forme de pastilles colorées."""
    if not report.checks:
        return

    rows_html = []
    for c in report.checks:
        if c.ok:
            css_class = "ok"
            symbol = "✓"
            chip_label = "OK"
        else:
            css_class = c.level  # "error" | "warning" | "info"
            symbol = {"error": "✕", "warning": "⚠", "info": "ℹ"}.get(c.level, "•")
            chip_label = {
                "error": "Erreur",
                "warning": "Attention",
                "info": "Info",
            }.get(c.level, c.level)
        # IMPORTANT : pas d'indentation dans le HTML. Markdown traite tout bloc
        # indenté de 4+ espaces comme un bloc de code, même avec
        # unsafe_allow_html=True — le HTML serait alors affiché tel quel.
        rows_html.append(
            f'<div class="status-row" style="margin-bottom:0.4rem;">'
            f'<div class="sr-left">'
            f'<span style="font-weight:700;font-size:0.95rem;">{symbol}</span>'
            f'<span class="sr-name">{c.label}</span>'
            f'<span style="color:#475569;font-size:0.78rem;">— {c.detail}</span>'
            f'</div>'
            f'<span class="badge {css_class}">{chip_label}</span>'
            f'</div>'
        )
    st.markdown(
        "<div style='margin-top:0.5rem;'>" + "".join(rows_html) + "</div>",
        unsafe_allow_html=True,
    )

    if report.has_error:
        st.error(
            "Au moins un prérequis n'est pas satisfait. Corrigez-le pour "
            "activer le bouton « Lancer le calcul »."
        )
    elif report.has_warning:
        st.warning(
            "Le calcul est possible mais un point mérite attention "
            "(voir les pastilles ambre ci-dessus)."
        )


def render_method(latex: str, blurb: str) -> None:
    """Carte ② Méthode : formule + paragraphe explicatif."""
    if latex:
        st.latex(latex)
    if blurb:
        st.markdown(blurb)


def render_raster(
    da: xr.DataArray,
    *,
    title: str = "",
    cbar_label: str = "",
    cmap="viridis",
    robust: bool = True,
    vmin: float | None = None,
    vmax: float | None = None,
    norm=None,
    extend: str | None = None,
    dpi: int = 110,
) -> bytes | None:
    """Rend un raster 2D dans la page (PNG bytes → `st.image`).

    Plus fiable que `st.pyplot(fig)` quand on enchaîne plusieurs figures dans
    des tabs imbriqués : on coupe le lien avec l'état matplotlib partagé en
    fermant la figure dès l'export. Retourne les bytes PNG (utiles pour un
    `st.download_button` derrière, sans recalculer).

    Pour utiliser une palette QGIS discrète (SST ou anomalies), passer les
    kwargs `**sst_kwargs()` / `**anomaly_kwargs()` de `core.colormaps` —
    ils remplissent `cmap`, `norm` et `extend` d'un coup.
    """
    try:
        fig = raster_figure(
            da,
            title=title,
            cbar_label=cbar_label,
            cmap=cmap,
            robust=robust,
            vmin=vmin,
            vmax=vmax,
            norm=norm,
            extend=extend,
        )
        buf = io.BytesIO()
        fig.savefig(buf, format="png", dpi=dpi, bbox_inches="tight")
        plt.close(fig)
        png = buf.getvalue()
        st.image(png, width="stretch")
        return png
    except Exception as e:  # noqa: BLE001
        st.error(f"Rendu raster indisponible : {e}")
        return None


# ─── Sérialisation cachée pour les boutons de téléchargement ────────────────
# Les fonctions `dataarray_to_*_bytes` re-sérialisent à chaque rerun ;
# pour un raster annuel (1701×2401×41) c'est 5–10 s en mémoire. On les
# enveloppe d'un `@st.cache_data` keyé sur une étiquette stable (passée par
# l'appelant) afin que les changements de widgets (slider d'année, etc.) ne
# relancent pas la sérialisation.

@st.cache_data(show_spinner=False)
def cached_netcdf_bytes(cache_key: str, _da: xr.DataArray) -> bytes:
    """Bytes NetCDF cachés. `cache_key` doit refléter la donnée (ex. run_dir
    + step_id) — c'est l'invalidation. `_da` n'est pas hashé (préfixe `_`)."""
    return dataarray_to_netcdf_bytes(_da)


@st.cache_data(show_spinner=False)
def cached_geotiff_bytes(cache_key: str, _da: xr.DataArray) -> bytes:
    """Bytes GeoTIFF cachés. `cache_key` doit inclure l'index sélectionné
    (année, mois…)."""
    return dataarray_to_geotiff_bytes(_da)


@st.cache_data(show_spinner=False)
def cached_disk_bytes(path: str, mtime: float) -> bytes:
    """Bytes lus depuis un fichier sur disque, mis en cache (clé : chemin + mtime).

    À préférer à `cached_netcdf_bytes` quand le NetCDF complet existe déjà
    sur disque (sortie de `compute_*`) — évite la sérialisation xarray
    coûteuse qui matérialise toute la DataArray en RAM.
    """
    from pathlib import Path as _Path
    return _Path(path).read_bytes()


def lazy_download_button(
    *,
    label: str,
    file_path,
    download_name: str,
    mime: str,
    key: str,
    threshold_mb: float = 200,
) -> None:
    """Bouton de téléchargement « à la demande » pour les fichiers lourds.

    En dessous de `threshold_mb`, comportement standard. Au-dessus, un bouton
    « Préparer » s'affiche d'abord ; les bytes ne sont chargés qu'au clic
    explicite — évite que chaque rerun gonfle la RAM avec les ~8 Go d'un
    NetCDF mensuel.
    """
    from pathlib import Path as _Path

    p = _Path(file_path)
    if not p.is_file():
        st.warning(f"Fichier introuvable : `{p}`")
        return

    size_mb = p.stat().st_size / 1e6
    ready_key = f"{key}:_ready"

    # Petit fichier OU déjà préparé → download direct
    if size_mb < threshold_mb or st.session_state.get(ready_key):
        st.download_button(
            label,
            data=cached_disk_bytes(str(p), p.stat().st_mtime),
            file_name=download_name,
            mime=mime,
            key=key,
        )
        return

    if st.button(
        f"Préparer {label} (~{size_mb:.0f} Mo)",
        key=f"{key}:_prep",
        help=(
            "Le fichier est volumineux. La préparation charge les bytes une "
            "fois ; ensuite le téléchargement est instantané pour cette "
            "session."
        ),
    ):
        st.session_state[ready_key] = True
        st.rerun()
    st.caption(f"Aussi disponible sur disque : `{p}`")


def render_timeseries(
    times,
    values,
    *,
    title: str = "",
    y_label: str = "",
    trend_line=None,
    trend_label: str = "",
    series_label: str = "Série",
    series_color: str = "#0EA5E9",
    trend_color: str = "#DC2626",
    dpi: int = 110,
) -> bytes | None:
    """Rend une série temporelle (matplotlib → PNG → `st.image`).

    Retourne les bytes PNG. Si une `trend_line` est fournie, elle est tracée
    en dash. Pas de Plotly : matplotlib + `st.image` est plus prévisible côté
    Streamlit pour le mode pédagogique (pas de divergence d'apparence selon
    le browser, et les bytes servent au `download_button`).
    """
    try:
        fig, ax = plt.subplots(figsize=(10, 4.2))
        ax.plot(
            times, values, color=series_color, marker="o", markersize=3,
            linewidth=1.2, label=series_label,
        )
        if trend_line is not None:
            ax.plot(
                times, trend_line, color=trend_color, linestyle="--",
                linewidth=2, label=trend_label or "Tendance",
            )
        if title:
            ax.set_title(title)
        if y_label:
            ax.set_ylabel(y_label)
        ax.set_xlabel("Temps")
        ax.grid(True, alpha=0.3)
        ax.legend(loc="best", fontsize=9)
        buf = io.BytesIO()
        fig.savefig(buf, format="png", dpi=dpi, bbox_inches="tight")
        plt.close(fig)
        png = buf.getvalue()
        st.image(png, width="stretch")
        return png
    except Exception as e:  # noqa: BLE001
        st.error(f"Rendu série temporelle indisponible : {e}")
        return None


def render_files_overview(files: list, *, max_rows: int = 10) -> None:
    """Carte ① — Aperçu condensé de la liste de fichiers retenus."""
    n = len(files)
    if n == 0:
        st.info("Aucun fichier retenu sur cette période.")
        return
    sample = [f.name for f in files[:max_rows]]
    extra = "" if n <= max_rows else f"\n… (+{n - max_rows} autres)"
    st.markdown(
        f"**{n} fichier(s) NetCDF** retenus sur la période :\n```\n"
        + "\n".join(sample) + extra + "\n```"
    )
