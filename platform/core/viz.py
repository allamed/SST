"""Helpers de visualisation partagés par les pages Streamlit.

- `raster_figure` : rend un DataArray 2D en figure matplotlib (utilisable via
  `st.pyplot` et exportable PNG/PDF via `core.exports`).
- `timeseries_figure` : trace une série temporelle Plotly avec tendance optionnelle.
"""

from __future__ import annotations

from typing import Sequence

import matplotlib.pyplot as plt
import numpy as np
import plotly.graph_objects as go
import xarray as xr


def raster_figure(
    da: xr.DataArray,
    title: str = "",
    cbar_label: str = "",
    cmap="viridis",
    robust: bool = True,
    vmin: float | None = None,
    vmax: float | None = None,
    norm=None,
    extend: str | None = None,
) -> plt.Figure:
    """Rend un DataArray (lat, lon) sous matplotlib. Renvoie la figure.

    `cmap` peut être un nom matplotlib OU une instance de `Colormap` (ex.
    palettes QGIS de `core.colormaps`). Si `norm` est fourni (typiquement
    une `BoundaryNorm`), il prévaut sur `vmin/vmax/robust`. `extend` ∈
    `{"neither","both","min","max"}` pour les flèches d'extension de la
    colorbar.
    """
    fig, ax = plt.subplots(figsize=(8, 6))
    plot_kwargs: dict = dict(ax=ax, cmap=cmap, add_colorbar=True)
    if norm is not None:
        plot_kwargs["norm"] = norm
    else:
        if robust and vmin is None and vmax is None:
            plot_kwargs["robust"] = True
        if vmin is not None:
            plot_kwargs["vmin"] = vmin
        if vmax is not None:
            plot_kwargs["vmax"] = vmax
    if extend is not None:
        plot_kwargs["extend"] = extend
    plot_kwargs["cbar_kwargs"] = {"label": cbar_label} if cbar_label else None
    da.plot(**plot_kwargs)
    ax.set_xlabel("Longitude")
    ax.set_ylabel("Latitude")
    if title:
        ax.set_title(title)
    fig.tight_layout()
    return fig


def timeseries_figure(
    times: np.ndarray | Sequence,
    values: np.ndarray | Sequence,
    title: str = "",
    y_label: str = "Valeur",
    trend_line: np.ndarray | Sequence | None = None,
    trend_label: str = "Tendance",
    series_label: str = "Série",
) -> go.Figure:
    """Figure Plotly avec optionnellement une droite de tendance."""
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=times,
            y=values,
            mode="lines+markers",
            name=series_label,
            marker=dict(size=4),
            line=dict(width=1.5),
        )
    )
    if trend_line is not None:
        fig.add_trace(
            go.Scatter(
                x=times,
                y=trend_line,
                mode="lines",
                name=trend_label,
                line=dict(dash="dash", width=2),
            )
        )
    fig.update_layout(
        title=title,
        xaxis_title="Temps",
        yaxis_title=y_label,
        template="plotly_white",
        height=450,
        margin=dict(l=40, r=20, t=50, b=40),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    return fig


def raster_figure_to_matplotlib_pdf(da: xr.DataArray, **kwargs) -> plt.Figure:
    """Alias pratique pour générer une figure haute qualité destinée au PDF."""
    return raster_figure(da, **kwargs)
