"""Generate figures/calibration_labse_points.pdf (Figure fig:calib_points) -- one panel per
trajectory, with the actual (raw, gold) points the shipped LaBSE calibration was fitted on, so
it can be regenerated whenever the calibration is rebuilt instead of hand-made.

Companion to the main text's schematic Figure fig:calib (plateau-ramp-plateau, no points, all
three trajectories on one axis): this appendix figure trades that figure's at-a-glance
comparability for fit-quality detail, showing exactly how tight each trajectory's points sit
around its own fitted line -- the thing a single pooled R2/LOO-MAE number summarizes but does
not show directly.

Data source, same protocol as the other figures: tools/build_calibration.py's own
points_from_results(path, pair=None), pooled over both language pairs and all ten Pi
partitions -- the exact points the fit was computed on, not a re-derivation.

Usage: python COLING_2027___Comparability_measures_for_ATE/scripts/generate_calibration_points_figure.py
Writes: COLING_2027___Comparability_measures_for_ATE/figures/calibration_labse_points.pdf
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from build_calibration import TRAJECTORIES, points_from_results  # noqa: E402

CALIB = ROOT / "calibrations" / "labse__europarl-enfr-ennl.json"
RESULTS = ROOT / "experiments" / "04b_sentence_transformer" / "results-labse.json"
OUT = Path(__file__).resolve().parents[1] / "figures" / "calibration_labse_points.pdf"

TRAJ_STYLE = {
    "ga": {"color": "#4477AA", "label": "$G_a$"},
    "gb": {"color": "#CCBB44", "label": "$G_b$"},
    "gc": {"color": "#228833", "label": "$G_c$"},
}


def _calibrate(raw: float, slope: float, intercept: float) -> float:
    return float(np.clip(slope * raw + intercept, 0.0, 1.0))


def main() -> None:
    calib = json.loads(CALIB.read_text(encoding="utf-8"))
    pooled = points_from_results(RESULTS, pair=None)

    fig, axes = plt.subplots(1, 3, figsize=(7.2, 2.9), sharey=True)
    for ax, tr in zip(axes, TRAJECTORIES):
        style = TRAJ_STYLE[tr]
        t = calib["trajectories"][tr]
        pts = np.array(pooled[tr]["points"], float)
        ax.scatter(pts[:, 0], pts[:, 1], s=10, color=style["color"], alpha=0.4, linewidths=0,
                  zorder=2)

        lo, hi = t["raw_range"]
        xs = np.linspace(lo, hi, 100)
        ys = [_calibrate(x, t["slope"], t["intercept"]) for x in xs]
        ax.plot(xs, ys, color=style["color"], linewidth=1.8, zorder=3)

        loo = calib["evaluation"]["loo_mae_calibrated"][tr]
        ax.set_title(f"{style['label']}\n$R^2={t['r2']:.3f}$, LOO-MAE$={loo}$",
                    fontsize=8.5, linespacing=1.6)
        ax.set_xlabel("Raw $M^{labse}_{soft}$")
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
    axes[0].set_ylabel("Gold / calibrated")
    axes[0].set_ylim(-0.02, 1.02)
    fig.tight_layout()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
