"""Generate figures/exp11b_sizecurve.pdf (Figure fig:exp11b) from the Ga-span bound curve each
calibration file ships (regime.ga_span_bound_curve), so it can be regenerated whenever a
calibration is rebuilt instead of hand-made.

The curve itself is produced by experiments/11b_domain_shift/size_curves.py's pool-size sweep
(1.5x the max-over-pairs 97.5th percentile of the corpus's own Ga-span-homogeneity statistic at
each size) and is already baked into each shipped calibration file -- this script reads it
straight from there rather than recomputing it from the raw sweep JSON.

Usage: python COLING_2027___Comparability_measures_for_ATE/scripts/generate_exp11b_figure.py
Writes: COLING_2027___Comparability_measures_for_ATE/figures/exp11b_sizecurve.pdf
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[2]
CALIB_DIR = ROOT / "calibrations"
OUT = Path(__file__).resolve().parents[1] / "figures" / "exp11b_sizecurve.pdf"

CURVES = {
    "LaBSE (pooled)": {"file": "labse__europarl-enfr-ennl.json", "color": "#4477AA", "linestyle": "-"},
    "EmbeddingGemma (en-fr)": {"file": "embeddinggemma-300m__europarl-en-fr.json",
                               "color": "#CCBB44", "linestyle": "--"},
    "EmbeddingGemma (en-nl)": {"file": "embeddinggemma-300m__europarl-en-nl.json",
                               "color": "#228833", "linestyle": ":"},
}


def main() -> None:
    fig, ax = plt.subplots(figsize=(4.2, 3.2))
    for label, spec in CURVES.items():
        d = json.loads((CALIB_DIR / spec["file"]).read_text(encoding="utf-8"))
        curve = d["regime"]["ga_span_bound_curve"]
        ax.plot(curve["sizes"], curve["bound_pct"], color=spec["color"],
                linestyle=spec["linestyle"], marker="o", markersize=3.5, linewidth=1.8,
                label=label)

    ax.set_xscale("log")
    ax.set_xlabel("Pool size (documents per side)")
    ax.set_ylabel("Ga-span bound (%)")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(axis="y", color="0.88", linewidth=0.6, zorder=0)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, loc="upper right", fontsize=8)
    fig.tight_layout()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT)
    print(f"wrote {OUT}")

    for label, spec in CURVES.items():
        d = json.loads((CALIB_DIR / spec["file"]).read_text(encoding="utf-8"))
        curve = d["regime"]["ga_span_bound_curve"]
        print(label, dict(zip(curve["sizes"], curve["bound_pct"])))


if __name__ == "__main__":
    main()
