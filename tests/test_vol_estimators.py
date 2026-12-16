"""Six-month and EWMA variance estimators for the robustness table."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from ballast import vol_estimators
from ballast.managed import build_managed, realized_variance


def _daily(months: int = 12, seed: int = 0) -> pd.Series:
    days = pd.bdate_range("2000-01-03", periods=21 * months)
    rng = np.random.default_rng(seed)
    return pd.Series(rng.normal(0.0, 0.01, len(days)), index=days)


def test_six_month_is_the_mean_of_six_monthly_variances_by_hand() -> None:
    idx = pd.period_range("2000-01", periods=7, freq="M", name="month")
    rv = pd.Series([1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 13.0], index=idx)
    out = vol_estimators.six_month(rv)
    # June: (1+...+6)/6 = 3.5; July: (2+3+4+5+6+13)/6 = 5.5. Earlier months are dropped.
    assert list(out.index.astype(str)) == ["2000-06", "2000-07"]
    assert out.tolist() == pytest.approx([3.5, 5.5])


def test_ewma_by_hand_on_a_short_series() -> None:
    days = pd.to_datetime(["2000-01-03", "2000-01-04", "2000-02-01"])
    r = pd.Series([0.1, 0.2, 0.3], index=days)
    s1 = 0.01
    s2 = 0.94 * s1 + 0.06 * 0.04
    s3 = 0.94 * s2 + 0.06 * 0.09
    full = (r**2).ewm(alpha=0.06, adjust=False).mean()
    assert full.tolist() == pytest.approx([s1, s2, s3])
    saved = vol_estimators.BURN_IN_MONTHS
    try:
        vol_estimators.BURN_IN_MONTHS = 0
        out = vol_estimators.ewma(r)
    finally:
        vol_estimators.BURN_IN_MONTHS = saved
    assert out.tolist() == pytest.approx([22 * s2, 22 * s3])


@pytest.mark.parametrize("method", ["mm6", "cowy6", "ewma"])
def test_estimate_for_a_month_uses_no_later_returns(method: str) -> None:
    daily = _daily()
    base = realized_variance(daily, method)  # type: ignore[arg-type]
    changed = daily.copy()
    changed[changed.index >= pd.Timestamp("2000-09-01")] *= 5.0
    after = realized_variance(changed, method)  # type: ignore[arg-type]
    before_sept = base.index < pd.Period("2000-09", "M")
    pd.testing.assert_series_equal(base[before_sept], after[before_sept])
    assert not np.allclose(base[~before_sept], after[~before_sept])


@pytest.mark.parametrize("method", ["mm6", "cowy6", "ewma"])
def test_managed_factor_builds_with_each_estimator(method: str) -> None:
    daily = _daily()
    monthly = daily.groupby(daily.index.to_period("M")).sum()
    rv = realized_variance(daily, method)  # type: ignore[arg-type]
    m = build_managed(monthly, rv)
    assert m.managed.std(ddof=1) == pytest.approx(m.original.std(ddof=1))
    assert m.original.index[0] == rv.index[0] + 1
