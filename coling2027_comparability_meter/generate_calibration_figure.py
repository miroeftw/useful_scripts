"""Generate figures/calibration_labse.pdf (Figure fig:calib) from the shipped LaBSE calibration
file, so it can be regenerated whenever the calibration is rebuilt instead of hand-made.

This is a stylized, full-axis illustration of the calibration's three trajectories, not a
literal plot of ``calibrate(raw)`` for every raw value -- that function clips at 0/1 uniformly
and would not show the asymmetry the paper's methodology describes. Each trajectory has its
own gold-scale floor/ceiling, matching the redesigned gold construction
(tools/build_calibration.py's ``redesigned_gold``): Ga spans [0.8, 1.0] (it never goes below
the same-domain non-parallel floor it shares with Gc), Gb spans [0.0, 1.0] (the untouched
legacy scale), Gc spans [0.0, 0.8] (it never exceeds the naturally-comparable ceiling it
shares with Ga). For each trajectory, this solves the shipped slope/intercept for the raw
value at which the fitted line crosses its own floor and ceiling, and draws a flat-ramp-flat
line: a plateau at the floor for every raw below that crossing, the fitted line in between, and
a plateau at the ceiling above the other crossing. Ga's lower plateau and Gc's upper plateau
both sit at 0.8 and their crossings land within half a percentage point of each other (see the
Methodology section) -- the visual "meeting point" the figure is built to show.

The appendix presents each group on its own panel with the actual (raw, gold) points overlaid,
for readers who want the fit quality itself; this figure stays schematic on purpose.

Usage: python COLING_2027___Comparability_measures_for_ATE/scripts/generate_calibration_figure.py
Writes: COLING_2027___Comparability_measures_for_ATE/figures/calibration_labse.pdf
"""

from __future__ import annotations

import colorsys
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

ROOT = Path(__file__).resolve().parents[2]
CALIB = ROOT / "calibrations" / "labse__europarl-enfr-ennl.json"
OUT = Path(__file__).resolve().parents[1] / "figures" / "calibration_labse.pdf"

# Same Ga/Gb/Gc colors as generate_exp07_figure.py and generate_exp10d_figure.py, for visual
# consistency across the paper's figures; linestyle is the primary differentiator here since
# color alone would clash with the red-to-green band shading behind the lines.
TRAJ_STYLE = {
    "ga": {"color": "#4477AA", "linestyle": "-", "label": "$G_a$", "floor": 0.80, "ceiling": 1.00},
    "gb": {"color": "#CCBB44", "linestyle": "--", "label": "$G_b$", "floor": 0.00, "ceiling": 1.00},
    "gc": {"color": "#228833", "linestyle": ":", "label": "$G_c$", "floor": 0.00, "ceiling": 0.80},
}
TRAJECTORIES = ("ga", "gb", "gc")


def _band_ramp(n: int) -> list[str]:
    """n pastel colors, hue sweeping red (0 deg) to green (120 deg) at fixed lightness/
    saturation, for the ordered not_comparable -> parallel band shading."""
    out = []
    for i in range(n):
        hue = (i / (n - 1)) * (120 / 360)
        r, g, b = colorsys.hls_to_rgb(hue, 0.82, 0.55)
        out.append((r, g, b))
    return out


def main() -> None:
    calib = json.loads(CALIB.read_text(encoding="utf-8"))

    fig, ax = plt.subplots(figsize=(4.4, 3.8))

    bands = sorted(calib["bands"], key=lambda b: b["min"])
    ramp = _band_ramp(len(bands))
    for b, color in zip(bands, ramp):
        ax.axhspan(max(b["min"], 0.0), min(b["max"], 1.0), color=color, zorder=0)

    for tr in TRAJECTORIES:
        style = TRAJ_STYLE[tr]
        slope = calib["trajectories"][tr]["slope"]
        intercept = calib["trajectories"][tr]["intercept"]
        floor, ceiling = style["floor"], style["ceiling"]
        x_lo = min(max((floor - intercept) / slope, 0.0), 1.0)
        x_hi = min(max((ceiling - intercept) / slope, 0.0), 1.0)
        xs = [0.0, x_lo, x_hi, 1.0]
        ys = [floor, floor, ceiling, ceiling]
        ax.plot(xs, ys, color=style["color"], linestyle=style["linestyle"], linewidth=2.2,
                zorder=3, solid_capstyle="round", dash_capstyle="round")

    ax.set_xlabel("Raw $M^{labse}_{soft}$")
    ax.set_ylabel("Calibrated comparability")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    traj_handles = [Line2D([0], [0], color=s["color"], linestyle=s["linestyle"], linewidth=2.2,
                          label=s["label"]) for s in TRAJ_STYLE.values()]
    ax.legend(handles=traj_handles, frameon=False, loc="lower right")

    band_handles = [Patch(facecolor=color, label=b["name"].replace("_", " "))
                    for b, color in zip(bands, ramp)]
    fig.legend(handles=band_handles, frameon=False, loc="lower center", ncol=3,
              fontsize=7.5, bbox_to_anchor=(0.5, -0.02))
    fig.tight_layout(rect=(0, 0.14, 1, 1))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT)
    print(f"wrote {OUT}")

    for tr in TRAJECTORIES:
        t = calib["trajectories"][tr]
        loo = calib["evaluation"]["loo_mae_calibrated"][tr]
        print(f"{tr}: n={t['n_points']}  R2={t['r2']:.3f}  observed_raw_range={t['raw_range']}  "
              f"LOO-MAE={loo}")


if __name__ == "__main__":
    main()
