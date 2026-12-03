"""Generate figures/exp07_retention.pdf (Figure fig:exp07) from
experiments/07_greedy_adjuster/results-{labse,gemma}.json, so it can be regenerated whenever
that experiment is rerun instead of hand-made.

Exp 07 only tests three degradation levels (N50, N70, N90) per group and language pair -- not
the full N00-N90 grid; TEST_LEVELS = {50, 70, 90} in experiments/07_greedy_adjuster/validate.py.
The figure's caption must say this explicitly, not "for each... degradation level".

Pooling across the two language pairs: each results file already aggregates each (group,
pair, level) cell over the ten Pi partitions into {mean, std, n=10}. To pool en-fr and en-nl into
one (group, level) bar with its error bar, this combines the two groups' mean/std/n directly
(exact, given only summary statistics, not the raw per-Pi values): the combined mean is the
n-weighted average, and the combined population variance is
  E[X^2]_pooled - mean_pooled^2,  where E[X^2] of a group = std^2 + mean^2.
This reproduces exactly what np.std() over the pooled 20 raw values would give (aggregate_over_pi
uses ddof=0), without needing those raw values.

Usage: python COLING_2027___Comparability_measures_for_ATE/scripts/generate_exp07_figure.py
Writes: COLING_2027___Comparability_measures_for_ATE/figures/exp07_retention.pdf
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
OUT = Path(__file__).resolve().parents[1] / "figures" / "exp07_retention.pdf"
ETA = 0.80
GROUPS = ["Ga", "Gb", "Gc"]
PAIRS = ["en-fr", "en-nl"]
# A fixed categorical order, not cycled, consistent across both panels, and consistent with the
# rest of the project's figures (same blue/yellow-orange pair as the "filtered"/"random" bars in
# generate_exp10a_figure.py).
GROUP_COLOR = {"Ga": "#4477AA", "Gb": "#CCBB44", "Gc": "#228833"}


def pool_mean_std(m1: float, s1: float, n1: int, m2: float, s2: float, n2: int) -> tuple[float, float]:
    grand = (n1 * m1 + n2 * m2) / (n1 + n2)
    e2 = (n1 * (s1 ** 2 + m1 ** 2) + n2 * (s2 ** 2 + m2 ** 2)) / (n1 + n2)
    return grand, math.sqrt(max(e2 - grand ** 2, 0.0))


def retention_at_eta(level: dict, eta: float) -> dict | None:
    row = next((e for e in level["eta_table"] if e["eta"]["mean"] == eta), None)
    return row["retention"] if row else None


def pooled_retention(results_path: Path) -> dict:
    """{group: {level_pct: (mean, std)}} pooled over en-fr and en-nl."""
    data = json.loads(results_path.read_text(encoding="utf-8"))
    out = {}
    for group in GROUPS:
        by_pair = {row["pair"]: row for row in data["results"][group]}
        levels = [lv["level_pct"] for lv in by_pair["en-fr"]["levels"]]
        out[group] = {}
        for i, lvl in enumerate(levels):
            r1 = retention_at_eta(by_pair["en-fr"]["levels"][i], ETA)
            r2 = retention_at_eta(by_pair["en-nl"]["levels"][i], ETA)
            if r1 is None or r2 is None:
                continue
            m, s = pool_mean_std(r1["mean"], r1["std"], r1["n"], r2["mean"], r2["std"], r2["n"])
            out[group][lvl] = (m, s)
    return out


def main() -> None:
    pooled = {enc: pooled_retention(path) for enc, path in RESULTS.items()}
    levels = sorted(next(iter(pooled.values()))["Ga"].keys())

    fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.2), sharey=True)
    x = range(len(levels))
    width = 0.25
    for ax, (enc, by_group) in zip(axes, pooled.items()):
        for gi, group in enumerate(GROUPS):
            means = [by_group[group][lvl][0] for lvl in levels]
            stds = [by_group[group][lvl][1] for lvl in levels]
            offset = (gi - 1) * width
            ax.bar([xi + offset for xi in x], means, width=width, yerr=stds, capsize=2,
                   color=GROUP_COLOR[group], label=f"${group[0]}_{group[1]}$", linewidth=0)
        ax.set_xticks(list(x))
        ax.set_xticklabels([f"$N_{{{lvl:02d}}}$" for lvl in levels])
        ax.set_title(enc)
        ax.set_xlabel("Degradation level")
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.grid(axis="y", color="0.85", linewidth=0.6, zorder=0)
        ax.set_axisbelow(True)
    axes[0].set_ylabel(f"Retention at $\\eta={ETA}$")
    axes[0].set_ylim(0, 1.0)
    axes[1].legend(frameon=False, loc="upper right")
    fig.tight_layout()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT)
    print(f"wrote {OUT}")

    for enc, by_group in pooled.items():
        for group in GROUPS:
            for lvl in levels:
                m, s = by_group[group][lvl]
                print(f"{enc:16s} {group} N{lvl:02d}  {m*100:.2f}% +/- {s*100:.2f}")


if __name__ == "__main__":
    main()
