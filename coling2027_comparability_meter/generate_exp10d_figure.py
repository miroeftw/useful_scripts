"""Generate figures/exp10d_composition_gemma.pdf (Figure fig:exp10d) from the actual retained
pairs, at the tightest exact count per pair, EmbeddingGemma track.

validate.py (Exp 10d) saves every condition's exact pairs to
experiments/10d_mixed_domain/corpora-gemma/<pair>/<condition>/pairs.tsv (a_id, b_id, cosine),
one row per retained pair. The ACTER filename convention (<domain>_<lang>_<id>) names the domain
directly, so the htfl/equi/cross-domain breakdown comes straight from those two columns -- no
need to recompute or replay the random conditions' RNG draws (see this script's previous version,
which gave up on that path too early: the ground truth was already on disk).

Usage: python COLING_2027___Comparability_measures_for_ATE/scripts/generate_exp10d_figure.py
Writes: COLING_2027___Comparability_measures_for_ATE/figures/exp10d_composition_gemma.pdf
"""

from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[2]
CORPORA = ROOT / "experiments" / "10d_mixed_domain" / "corpora-gemma"
OUT = Path(__file__).resolve().parents[1] / "figures" / "exp10d_composition_gemma.pdf"
TIGHTEST = {"en-fr": "n142", "en-nl": "n082"}
# Stacking order (bottom to top): htfl, mixed domain, equitation. Dict insertion order drives the
# stack order in main()'s loop. Orange-yellow matches the Gb color used across the other figures
# (generate_exp07_figure.py, generate_exp10a_figure.py). Short labels for the shared legend below
# the plot -- "Heart failure" / "Equitation" alone is enough, no need to repeat the domain name.
CAT_COLOR = {"Heart failure – heart failure": "#4477AA",
            "Different domain": "#BBBBBB",
            "Equitation – equitation": "#CCBB44"}
LEGEND_LABEL = {"Heart failure – heart failure": "Heart failure",
                "Different domain": "Different domain",
                "Equitation – equitation": "Equitation"}
# A segment gets an in-bar percentage label only once it's wide enough to hold the text legibly.
LABEL_MIN_SHARE = 0.08


def domain(doc_id: str) -> str:
    return doc_id.split("_", 1)[0]


def composition(pairs_tsv: Path) -> dict[str, float]:
    lines = pairs_tsv.read_text(encoding="utf-8").splitlines()[1:]  # skip header
    counts = {"htfl": 0, "equi": 0, "cross": 0}
    for line in lines:
        a_id, b_id, _ = line.split("\t")
        da, db = domain(a_id), domain(b_id)
        if da == db == "htfl":
            counts["htfl"] += 1
        elif da == db == "equi":
            counts["equi"] += 1
        else:
            counts["cross"] += 1
    n = len(lines)
    return {"n": n,
            "Heart failure – heart failure": counts["htfl"] / n,
            "Equitation – equitation": counts["equi"] / n,
            "Different domain": counts["cross"] / n}


def main() -> None:
    pairs = list(TIGHTEST)
    fig, axes = plt.subplots(1, len(pairs), figsize=(7.2, 3.0), sharey=True)
    handles, labels = None, None
    for ax, pair in zip(axes, pairs):
        suffix = TIGHTEST[pair]
        filt = composition(CORPORA / pair / f"filtered_{suffix}" / "pairs.tsv")
        rand = composition(CORPORA / pair / f"random_{suffix}" / "pairs.tsv")
        print(f"{pair} filtered n={filt['n']}: {filt}")
        print(f"{pair} random   n={rand['n']}: {rand}")
        x = range(2)
        bottom = [0.0, 0.0]
        for cat, color in CAT_COLOR.items():
            vals = [filt[cat], rand[cat]]
            bars = ax.bar(x, vals, bottom=bottom, color=color, label=LEGEND_LABEL[cat], linewidth=0)
            for bar, val in zip(bars, vals):
                if val >= LABEL_MIN_SHARE:
                    ax.text(bar.get_x() + bar.get_width() / 2, bar.get_y() + val / 2,
                            f"{val * 100:.0f}%", ha="center", va="center", fontsize=8)
            bottom = [b + v for b, v in zip(bottom, vals)]
        ax.set_xticks(list(x))
        ax.set_xticklabels(["Filtered", "Random"])
        ax.set_title(f"{pair.upper()} ($n={filt['n']}$)")
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        if handles is None:
            handles, labels = ax.get_legend_handles_labels()
    axes[0].set_ylabel("Share of pairs")
    axes[0].set_ylim(0, 1.0)
    fig.legend(handles, labels, frameon=False, loc="lower center", ncol=3,
               bbox_to_anchor=(0.5, -0.02))
    fig.tight_layout(rect=(0, 0.1, 1, 1))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
