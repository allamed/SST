"""Palettes de couleurs QGIS pour SST et anomalies (export utilisateur).

Format d'origine : export QGIS `DISCRETE`, où chaque ligne est `(seuil, R, G,
B, A, label)`. Le seuil est le **borne supérieure** du bin ; la première
ligne est le bin « < seuil₁ », la dernière ligne « > seuil_{N-1} ».

Conversion vers matplotlib :
- Une `ListedColormap` avec les N couleurs (dont la première et la dernière
  servent aux extensions « inférieur » et « supérieur »).
- Une `BoundaryNorm(boundaries, ncolors=N, extend='both')` où `boundaries`
  est la liste interne des seuils (sans les extrêmes ±∞).

Utiliser via les helpers `sst_kwargs()` / `anomaly_kwargs()` qui retournent
un dict directement passable à `render_raster(...)`.
"""

from __future__ import annotations

import matplotlib.colors as mcolors
import numpy as np


# ─── Palette SST (°C) — 22 bins discrets de 14 à 24 °C par pas de 0.5 ──────
_SST_COLORS_RGB = [
    (12, 15, 24),     # < 14
    (11, 8, 59),      # 14 - 14.5
    (14, 35, 67),     # 14.5 - 15
    (14, 75, 147),    # 15 - 15.5
    (23, 112, 195),   # 15.5 - 16
    (30, 136, 212),   # 16 - 16.5
    (144, 200, 255),  # 16.5 - 17
    (31, 79, 30),     # 17 - 17.5
    (74, 94, 29),     # 17.5 - 18
    (59, 122, 35),    # 18 - 18.5
    (95, 168, 51),    # 18.5 - 19
    (135, 198, 68),   # 19 - 19.5
    (194, 229, 107),  # 19.5 - 20
    (201, 219, 67),   # 20 - 20.5
    (240, 218, 46),   # 20.5 - 21
    (230, 166, 76),   # 21 - 21.5
    (221, 131, 48),   # 21.5 - 22
    (217, 94, 31),    # 22 - 22.5
    (197, 53, 20),    # 22.5 - 23
    (195, 32, 17),    # 23 - 23.5
    (135, 21, 27),    # 23.5 - 24
    (74, 14, 17),     # > 24
]

SST_CMAP = mcolors.ListedColormap(
    [tuple(c / 255 for c in rgb) for rgb in _SST_COLORS_RGB],
    name="sst_qgis",
)
SST_BOUNDARIES = np.arange(14.0, 24.0 + 1e-9, 0.5)  # 21 valeurs
SST_NORM = mcolors.BoundaryNorm(
    SST_BOUNDARIES, ncolors=len(_SST_COLORS_RGB), extend="both"
)


# ─── Palette Anomalies (ΔSST en °C) — 9 bins divergents centrés sur 0 ──────
_ANOM_COLORS_RGB = [
    (0, 32, 63),      # < -2
    (0, 63, 127),     # -2 ↔ -1.5
    (0, 102, 204),    # -1.5 ↔ -1
    (0, 153, 230),    # -1 ↔ -0.5
    (205, 235, 247),  # -0.5 ↔ 0
    (238, 207, 58),   # 0 ↔ 0.5
    (255, 140, 0),    # 0.5 ↔ 1
    (214, 0, 0),      # 1 ↔ 1.5
    (90, 10, 0),      # > 1.5
]

ANOMALY_CMAP = mcolors.ListedColormap(
    [tuple(c / 255 for c in rgb) for rgb in _ANOM_COLORS_RGB],
    name="anomaly_qgis",
)
ANOMALY_BOUNDARIES = np.array([-2.0, -1.5, -1.0, -0.5, 0.0, 0.5, 1.0, 1.5])
ANOMALY_NORM = mcolors.BoundaryNorm(
    ANOMALY_BOUNDARIES, ncolors=len(_ANOM_COLORS_RGB), extend="both"
)


# ─── Helpers pour utilisation directe ──────────────────────────────────────

def sst_kwargs() -> dict:
    """Kwargs à passer à `render_raster(...)` pour un raster SST brute (°C)."""
    return {"cmap": SST_CMAP, "norm": SST_NORM, "extend": "both"}


def anomaly_kwargs() -> dict:
    """Kwargs à passer à `render_raster(...)` pour un raster d'anomalies (°C)."""
    return {"cmap": ANOMALY_CMAP, "norm": ANOMALY_NORM, "extend": "both"}
