"""Two other variance estimators for the robustness check of 2026-12-16.

Both return one value per calendar month, built only from daily returns up to
the end of that month, on the same monthly-period index as
:func:`ballast.managed.realized_variance`. ``build_managed`` lags them by one
month, so the position in month ``t`` uses data through month ``t - 1``.

``six_month``  The mean of the last six monthly realized variances (the
               month itself and the five before), in the ``mm`` or ``cowy``
               definition. Months with fewer than six behind them are dropped.
``ewma``       An exponentially weighted average of squared daily returns with
               decay 0.94 (the RiskMetrics daily value, a half-life of about
               11 trading days), read on the last trading day of the month and
               multiplied by 22. The first six months are dropped as burn-in.

The scale of the estimate does not matter for the managed factor, because the
constant ``c`` rescales it; only its movement over time does.
"""

from __future__ import annotations

import pandas as pd

EWMA_DECAY = 0.94
SIX = 6
BURN_IN_MONTHS = 6


def six_month(monthly_rv: pd.Series) -> pd.Series:
    """Mean of the current and five previous monthly variances."""
    if not monthly_rv.index.is_monotonic_increasing:
        raise ValueError("monthly variances must be in order")
    full = monthly_rv.reindex(
        pd.period_range(monthly_rv.index[0], monthly_rv.index[-1], freq="M", name="month")
    )
    out = full.rolling(SIX, min_periods=SIX).mean().dropna()
    return out.rename("rv")


def ewma(daily: pd.Series, decay: float = EWMA_DECAY) -> pd.Series:
    """Month-end EWMA of squared daily returns, times 22."""
    clean = daily.dropna()
    if not isinstance(clean.index, pd.DatetimeIndex):
        raise TypeError("daily returns need a DatetimeIndex")
    smoothed = (clean**2).ewm(alpha=1.0 - decay, adjust=False).mean()
    month_end = smoothed.groupby(clean.index.to_period("M")).last() * 22.0
    month_end.index.name = "month"
    return month_end.iloc[BURN_IN_MONTHS:].rename("rv")
