"""Generate figures/exp07_eta_sweep.pdf (Figure fig:exp07_eta) from
experiments/07_greedy_adjuster/results-{labse,gemma}.json.

Table tab:exp07 (generate_exp07_table.py) fixes eta=0.80 and varies degradation level; this
figure does the complementary sweep, fixing nothing and varying eta over the four swept values
{0.70, 0.75, 0.80, 0.85} (TEST_ETAS in experiments/07_greedy_adjuster/validate.py), faceted by
both encoder and degradation level (2 x 3 = 6 panels), so every cell Table tab:exp07 reports at
eta=0.80 also appears here as one point on its curve.

Pooling across the two language pairs uses the same exact mean/std/n combination as
generate_exp07_figure.py (see that script's docstring for the derivation) rather than
approximating from the two pairs' raw per-Pi values, which this script does not have.

Usage: python COLING_2027___Comparability_measures_for_ATE/scripts/generate_exp07_eta_figure.py
Writes: COLING_2027___Comparability_measures_for_ATE/figures/exp07_eta_sweep.pdf
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[2]
RESULTS = {"LaBSE": ROOT / "experiments" / "07_greedy_adjuster" / "results-labse.json",
           "EmbeddingGemma": ROOT / "experiments" / "07_greedy_adjuster" / "results-gemma.json"}
OUT = Path(__file__).resolve().parents[1] / "figures" / "exp07_eta_sweep.pdf"
GROUPS = ["Ga", "Gb", "Gc"]
PAIRS = ["en-fr", "en-nl"]
LEVELS = [50, 70, 90]
ETAS = [0.70, 0.75, 0.80, 0.85]
# Same fixed categorical order as generate_exp07_figure.py.
GROUP_COLOR = {"Ga": "#4477AA", "Gb": "#CCBB44", "Gc": "#228833"}


def pool_mean_std(m1: float, s1: float, n1: int, m2: float, s2: float, n2: int) -> tuple[float, float]:
    grand = (n1 * m1 + n2 * m2) / (n1 + n2)
    e2 = (n1 * (s1 ** 2 + m1 ** 2) + n2 * (s2 ** 2 + m2 ** 2)) / (n1 + n2)
    return grand, math.sqrt(max(e2 - grand ** 2, 0.0))


def retention_curve(level: dict) -> dict:
    """{eta: retention_stats} for this (group, pair, level) cell."""
    return {e["eta"]["mean"]: e["retention"] for e in level["eta_table"]}


def pooled_curves(results_path: Path) -> dict:
    """{group: {level_pct: {eta: (mean, std)}}} pooled over en-fr and en-nl."""
    data = json.loads(results_path.read_text(encoding="utf-8"))
    out: dict = {}
    for group in GROUPS:
        by_pair = {row["pair"]: row for row in data["results"][group]}
        out[group] = {}
        for level_pct in LEVELS:
            lvl_fr = next(l for l in by_pair["en-fr"]["levels"] if l["level_pct"] == level_pct)
            lvl_nl = next(l for l in by_pair["en-nl"]["levels"] if l["level_pct"] == level_pct)
            curve_fr, curve_nl = retention_curve(lvl_fr), retention_curve(lvl_nl)
            out[group][level_pct] = {}
            for eta in ETAS:
                r1, r2 = curve_fr[eta], curve_nl[eta]
                m, s = pool_mean_std(r1["mean"], r1["std"], r1["n"], r2["mean"], r2["std"], r2["n"])
                out[group][level_pct][eta] = (m, s)
    return out


def main() -> None:
    pooled = {enc: pooled_curves(path) for enc, path in RESULTS.items()}

    fig, axes = plt.subplots(len(LEVELS), len(RESULTS), figsize=(7.2, 7.8), sharex=True, sharey=True)
    for col, (enc, by_group) in enumerate(pooled.items()):
        for row, level_pct in enumerate(LEVELS):
            ax = axes[row, col]
            for group in GROUPS:
                means = [by_group[group][level_pct][eta][0] for eta in ETAS]
                stds = [by_group[group][level_pct][eta][1] for eta in ETAS]
                ax.errorbar(ETAS, means, yerr=stds, color=GROUP_COLOR[group],
                            label=f"${group[0]}_{group[1]}$", marker="o", markersize=3,
                            linewidth=1.3, capsize=2)
            ax.spines["top"].set_visible(False)
            ax.spines["right"].set_visible(False)
            ax.grid(color="0.85", linewidth=0.6, zorder=0)
            ax.set_axisbelow(True)
            ax.set_xticks(ETAS)
            if row == 0:
                ax.set_title(enc)
            if row == len(LEVELS) - 1:
                ax.set_xlabel(r"$\eta$")
            if col == 0:
                ax.set_ylabel(f"$N_{{{level_pct}}}$\nRetention")
    axes[0, 0].set_ylim(0, 1.0)
    axes[0, -1].legend(frameon=False, loc="upper right")
    fig.tight_layout()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT)
    print(f"wrote {OUT}")

    for enc, by_group in pooled.items():
        for group in GROUPS:
            for level_pct in LEVELS:
                for eta in ETAS:
                    m, s = by_group[group][level_pct][eta]
                    print(f"{enc:16s} {group} N{level_pct:02d} eta={eta:.2f}  {m*100:.2f}% +/- {s*100:.2f}")


if __name__ == "__main__":
    main()
