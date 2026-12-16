"""Robustness of the headline to the variance estimator: last month, six months, EWMA.

    uv run python scripts/robustness.py [--draws N] [--fast]

Reads the factor files already in ``data/`` (no download) and writes
``results/robustness_vol_estimator.csv`` and ``results/robustness_vol_estimator.md``.
``--fast`` runs on the synthetic data and writes to a temporary directory.
"""

from __future__ import annotations

import argparse
import tempfile
import time
from pathlib import Path

import pandas as pd

from ballast.analysis import real_time_table, spanning_table
from ballast.data import load_factors
from ballast.managed import VarianceMethod
from ballast.synthetic import synthetic_factors

ROOT = Path(__file__).resolve().parents[1]

#: (label, in-sample method, real-time method). The first row is the published one.
ESTIMATORS: tuple[tuple[str, VarianceMethod, VarianceMethod], ...] = (
    ("last month", "mm", "cowy"),
    ("six months", "mm6", "cowy6"),
    ("EWMA, decay 0.94", "ewma", "ewma"),
)


def build(data, draws: int) -> pd.DataFrame:  # type: ignore[no-untyped-def]
    """One row per estimator and factor, extended sample."""
    frames = []
    for label, in_method, rt_method in ESTIMATORS:
        span = spanning_table(data, method=in_method)
        rt = real_time_table(data, method=rt_method, draws=draws)
        frames.append(
            pd.DataFrame(
                {
                    "estimator": label,
                    "factor": span.index,
                    "in_sample_first": span["first_month"].to_numpy(),
                    "alpha_pct_yr": span["alpha"].to_numpy(),
                    "alpha_t_nw": span["alpha_t_nw"].to_numpy(),
                    "alpha_p_nw_holm": span["alpha_p_nw_holm"].to_numpy(),
                    "turnover": span["mean_abs_weight_change"].to_numpy(),
                    "real_time_first": rt["first_month"].to_numpy(),
                    "sr_diff": rt["sr_diff"].to_numpy(),
                    "sr_p_boot": rt["sr_p_boot"].to_numpy(),
                    "sr_p_boot_holm": rt["sr_p_boot_holm"].to_numpy(),
                }
            )
        )
    return pd.concat(frames, ignore_index=True)


def markdown(table: pd.DataFrame, draws: int) -> str:
    """Format the table as markdown."""
    lines = [
        "# The headline under three variance estimators",
        "",
        "Extended sample. In sample: alpha in % a year with the Newey-West t-statistic, a star",
        "for a Holm-adjusted p below 0.05 across six factors. Real time: Sharpe-ratio gain of",
        "the combination over the plain factor, block-bootstrap p "
        f"({draws} draws), star as before.",
        "Before costs.",
        "",
        "| Factor | Estimator | Alpha (t) | Turnover | Real-time gain [p] |",
        "|---|---|---:|---:|---:|",
    ]
    for factor in table["factor"].unique():
        for r in table[table["factor"] == factor].itertuples():
            a_star = "\\*" if r.alpha_p_nw_holm < 0.05 else ""
            s_star = "\\*" if r.sr_p_boot_holm < 0.05 else ""
            lines.append(
                f"| {factor} | {r.estimator} | {r.alpha_pct_yr:.2f} ({r.alpha_t_nw:.2f}){a_star} "
                f"| {r.turnover:.2f} | {r.sr_diff:+.2f} [{r.sr_p_boot:.3f}]{s_star} |"
            )
    return "\n".join(lines) + "\n"


def main() -> None:
    """Run the three estimators and write the tables."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--fast", action="store_true", help="synthetic data, 199 draws")
    parser.add_argument("--data-dir", type=Path, default=ROOT / "data")
    parser.add_argument("--draws", type=int, default=4999)
    args = parser.parse_args()
    started = time.perf_counter()
    if args.fast:
        data, draws = synthetic_factors(), 199
        out = Path(tempfile.mkdtemp(prefix="ballast-robust-"))
    else:
        data, draws, out = load_factors(args.data_dir), args.draws, ROOT / "results"
    table = build(data, draws)
    out.mkdir(parents=True, exist_ok=True)
    table.to_csv(
        out / "robustness_vol_estimator.csv", index=False, float_format="%.6f", lineterminator="\n"
    )
    text = markdown(table, draws)
    (out / "robustness_vol_estimator.md").write_text(text, encoding="utf-8", newline="\n")
    print(text)
    print(f"done in {time.perf_counter() - started:.1f}s")


if __name__ == "__main__":
    main()
