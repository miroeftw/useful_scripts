"""Generate figures/exp10a_extractors.pdf (Figure fig:exp10a) from
experiments/10a_acter_ate/results-labse.json.

Precision at the top 100 terms, for each of the five extractors, filtered vs random, with LaBSE.
Filtered conditions are at four eta thresholds (0.73, 0.75, 0.77, 0.79); random conditions are
size-matched to each. Bars average over all four thresholds, both sides of each pair, and both
language pairs (16 values per bar); error bars show the standard deviation over those 16 values.

Usage: python COLING_2027___Comparability_measures_for_ATE/scripts/generate_exp10a_figure.py
Writes: COLING_2027___Comparability_measures_for_ATE/figures/exp10a_extractors.pdf
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "experiments" / "10a_acter_ate" / "results-labse.json"
OUT = Path(__file__).resolve().parents[1] / "figures" / "exp10a_extractors.pdf"
ETAS = ["eta073", "eta075", "eta077", "eta079"]
EXTRACTORS = [("yake", "YAKE"), ("se", "Sketch Engine"), ("tbxtools", "TBXTools"),
              ("dister", "DiSTER"), ("termostat", "TermoStat")]
KIND_COLOR = {"filtered": "#4477AA", "random": "#CCBB44"}


def collect(data: dict, extractor: str, kind: str) -> list[float]:
    vals = []
    for row in data["results"]["htfl"]:
        la, lb = row["pair"].split("-")
        for eta in ETAS:
            cond = row["conditions"].get(f"{kind}_{eta}")
            if not cond or extractor not in cond:
                continue
            ext = cond[extractor]
            for side in (la, lb):
                if side in ext and "k100" in ext[side]:
                    vals.append(ext[side]["k100"]["P"])
    return vals


def main() -> None:
    data = json.loads(RESULTS.read_text(encoding="utf-8"))

    fig, ax = plt.subplots(figsize=(6.4, 3.0))
    x = np.arange(len(EXTRACTORS))
    width = 0.32
    for ki, kind in enumerate(["filtered", "random"]):
        means, stds = [], []
        for extractor, _ in EXTRACTORS:
            vals = collect(data, extractor, kind)
            means.append(np.mean(vals))
            stds.append(np.std(vals))
            print(f"{kind:9s} {extractor:10s} mean={np.mean(vals):.4f} std={np.std(vals):.4f} n={len(vals)}")
        offset = (ki - 0.5) * width
        ax.bar(x + offset, means, width=width, yerr=stds, capsize=2,
               color=KIND_COLOR[kind], label=kind.capitalize(), linewidth=0)

    ax.set_xticks(list(x))
    ax.set_xticklabels([label for _, label in EXTRACTORS])
    ax.set_ylabel("Precision at 100")
    ax.set_ylim(0, 1.0)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(axis="y", color="0.85", linewidth=0.6, zorder=0)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, loc="upper right")
    fig.tight_layout()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
