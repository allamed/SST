"""Tests unitaires sur la régression linéaire de tendance."""

from __future__ import annotations

import numpy as np
import pandas as pd

from core.tendance import series_trend


def test_series_trend_recovers_known_slope():
    # Crée 240 mois (20 ans) avec pente = +0.05 °C/an
    times = pd.date_range("2000-01-15", periods=240, freq="MS").values
    years_dec = pd.DatetimeIndex(times).year + (pd.DatetimeIndex(times).month - 0.5) / 12
    values = 15.0 + 0.05 * (years_dec - years_dec[0])  # pas de bruit

    res = series_trend(np.array(times), np.array(values))
    np.testing.assert_allclose(res.slope_per_year, 0.05, atol=1e-6)
    np.testing.assert_allclose(res.slope_per_decade, 0.5, atol=1e-6)
    assert res.r_squared > 0.999


def test_series_trend_rejects_too_few_points():
    times = pd.date_range("2000-01-15", periods=2, freq="MS").values
    values = np.array([1.0, 2.0])
    try:
        series_trend(times, values)
    except ValueError:
        return
    raise AssertionError("Devait lever ValueError")
