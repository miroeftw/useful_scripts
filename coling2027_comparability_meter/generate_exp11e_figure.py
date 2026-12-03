"""Generate figures/exp11e_gate.pdf (Figure fig:exp11e) from experiments/11e_pair_invariance/
results.json, so it can be regenerated whenever that experiment is rerun instead of hand-made.

Shows each model's pooled leave-one-out MAE against its own span-scaled bound, one group of
bars per trajectory. The bound is the same for both models (it only depends on the trajectory's
gold span, not the model), so it is drawn once per trajectory as a reference marker rather than
a fourth bar. This is the figure for the gate itself (tools/check_calibration.py): a bar at or
below its bound passes.

Usage: python COLING_2027___Comparability_measures_for_ATE/scripts/generate_exp11e_figure.py
Writes: COLING_2027___Comparability_measures_for_ATE/figures/exp11e_gate.pdf
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "experiments" / "11e_pair_invariance" / "results.json"
OUT = Path(__file__).resolve().parents[1] / "figures" / "exp11e_gate.pdf"

TRAJECTORIES = ("ga", "gb", "gc")
MODEL_COLOR = {"labse": "#4477AA", "embeddinggemma-300m": "#CCBB44"}
MODEL_LABEL = {"labse": "LaBSE", "embeddinggemma-300m": "EmbeddingGemma"}


def main() -> None:
    d = json.loads(RESULTS.read_text(encoding="utf-8"))
    encoders = list(d["encoders"])

    fig, ax = plt.subplots(figsize=(4.4, 3.2))
    x = range(len(TRAJECTORIES))
    width = 0.32
    for mi, enc in enumerate(encoders):
        vals = [d["encoders"][enc]["pooled_loo_mae"][tr] for tr in TRAJECTORIES]
        offset = (mi - (len(encoders) - 1) / 2) * width
        bars = ax.bar([xi + offset for xi in x], vals, width=width, color=MODEL_COLOR[enc],
                     label=MODEL_LABEL[enc], linewidth=0, zorder=2)
        fails = [d["encoders"][enc]["transfers"][tr] is False for tr in TRAJECTORIES]
        for bar, fail in zip(bars, fails):
            if fail:
                ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.002, "fails",
                       ha="center", va="bottom", fontsize=7, color="0.2")

    bounds = [d["encoders"][encoders[0]]["bound"][tr] for tr in TRAJECTORIES]
    for xi, bound in zip(x, bounds):
        ax.plot([xi - width, xi + width], [bound, bound], color="0.15", linewidth=1.4,
               linestyle="--", zorder=3)
    ax.plot([], [], color="0.15", linewidth=1.4, linestyle="--", label="Gate bound")

    ax.set_xticks(list(x))
    ax.set_xticklabels(["$G_a$", "$G_b$", "$G_c$"])
    ax.set_ylabel("Pooled leave-one-out MAE")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(axis="y", color="0.88", linewidth=0.6, zorder=0)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, loc="upper left", fontsize=8)
    fig.tight_layout()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT)
    print(f"wrote {OUT}")

    for enc in encoders:
        print(enc, d["encoders"][enc]["pooled_loo_mae"], "bound", d["encoders"][enc]["bound"],
             "decision", d["encoders"][enc]["decision"])


if __name__ == "__main__":
    main()
