"""Generate figures/exp10bc_gbp_dister.pdf (Figure fig:exp10bc_gbp) from
experiments/10b_acter_btcm/results-gemma.json and
experiments/10c_acter_cta/results-gemma.json.

Gold Bilingual Precision (GBP) under Full, Filtered and Random, for the single
extractor+embedder combination that scores highest in both Table tab:exp10b_gbp and
Table tab:exp10c_gbp: DiSTER terms under the EmbeddingGemma term embedder (key
gbp_dister_gemma). EmbeddingGemma track only (LaBSE track dropped -- the same
qualitative pattern holds there, see the appendix tables). Two groups: document-level
(Exp 10b) and corpus-level (Exp 10c). Full bars average over both pairs (2 values);
Filtered and Random bars average over both pairs and all four eta/count conditions (8
values); error bars show the standard deviation over those values, as in
generate_exp10a_figure.py.

Usage: python COLING_2027___Comparability_measures_for_ATE/scripts/generate_exp10bc_gbp_figure.py
Writes: COLING_2027___Comparability_measures_for_ATE/figures/exp10bc_gbp_dister.pdf
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parents[1] / "figures" / "exp10bc_gbp_dister.pdf"
PAIRS = ("en-fr", "en-nl")
KEY = "gbp_dister_gemma"
CONDITIONS = ["full", "filtered", "random"]
# Matches Filtered/Random blue-yellow from generate_exp10a_figure.py's KIND_COLOR; Full gets the
# same green used for Gc elsewhere (generate_exp07_figure.py, generate_exp07_eta_figure.py).
COND_COLOR = {"full": "#228833", "filtered": "#4477AA", "random": "#CCBB44"}
GROUPS = [
    ("10b_acter_btcm", "gemma", "Document-level"),
    ("10c_acter_cta", "gemma", "Corpus-level"),
]


def collect(rows: dict, condition: str) -> list[float]:
    vals = []
    for pair in PAIRS:
        conds = rows[pair]["conditions"]
        if condition == "full":
            v = conds["full"].get(KEY)
            if v is not None:
                vals.append(v)
        else:
            for cond_name, cond in conds.items():
                if cond_name.startswith(condition + "_") and KEY in cond:
                    vals.append(cond[KEY])
    return vals


def main() -> None:
    fig, ax = plt.subplots(figsize=(4.4, 3.2))
    x = np.arange(len(GROUPS))
    width = 0.26

    for ci, condition in enumerate(CONDITIONS):
        means, stds = [], []
        for exp_dir, track, _ in GROUPS:
            data = json.loads((ROOT / "experiments" / exp_dir / f"results-{track}.json").read_text(encoding="utf-8"))
            rows = {r["pair"]: r for r in data["results"]["htfl"]}
            vals = collect(rows, condition)
            means.append(np.mean(vals))
            stds.append(np.std(vals))
            print(f"{exp_dir:16s} {track:6s} {condition:9s} mean={np.mean(vals):.4f} std={np.std(vals):.4f} n={len(vals)}")
        offset = (ci - 1) * width
        ax.bar(x + offset, means, width=width, yerr=stds, capsize=2,
               color=COND_COLOR[condition], label=condition.capitalize(), linewidth=0)

    ax.set_xticks(list(x))
    ax.set_xticklabels([label for _, _, label in GROUPS], fontsize=13)
    ax.set_ylabel("GBP", fontsize=18)
    ax.set_ylim(0, 0.85)
    ax.tick_params(axis="y", labelsize=13)
    ax.axvline(0.5, color="0.8", linewidth=0.8, linestyle="--", zorder=0)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(axis="y", color="0.85", linewidth=0.6, zorder=0)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, 1.14), ncol=3, fontsize=10)
    fig.tight_layout()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
