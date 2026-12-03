"""Generate the LaTeX rows of Table tab:btcm (Experiment 09a) and Table tab:cta (Experiment 09b)
from experiments/09a_btcm_europarl/results-labse.json and
experiments/09b_cta_europarl/results-labse.json.

Both tables had drifted from their source files in nearly every cell (differences of
0.001-0.003, e.g. the BTCM table's Random eta=0.80 column was off by up to 0.014 on N90).
This script is now the source of truth for both.

Every greedy row is immediately followed by its size-matched random row at the same eta
(random_eta070/075/080/085 all exist in the results files, not just random_eta080), so the
table reads as paired greedy-vs-random comparisons at each threshold rather than a single
random reference point.

Usage: python COLING_2027___Comparability_measures_for_ATE/scripts/generate_exp09_tables.py
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

CONDITIONS = [
    ("true_parallel", "True parallel"),
    ("greedy_eta070", r"Greedy $\eta{=}0.70$"),
    ("random_eta070", r"Random $\eta{=}0.70$"),
    ("greedy_eta075", r"Greedy $\eta{=}0.75$"),
    ("random_eta075", r"Random $\eta{=}0.75$"),
    ("greedy_eta080", r"Greedy $\eta{=}0.80$"),
    ("random_eta080", r"Random $\eta{=}0.80$"),
    ("greedy_eta085", r"Greedy $\eta{=}0.85$"),
    ("random_eta085", r"Random $\eta{=}0.85$"),
    ("nonparallel", "Non-parallel"),
]
# Table column order: N50 EN-FR, N50 EN-NL, N90 EN-FR, N90 EN-NL.
COLUMNS = [("en-fr", 50), ("en-nl", 50), ("en-fr", 90), ("en-nl", 90)]


def generate(results_path: Path, score_key: str) -> str:
    data = json.loads(results_path.read_text(encoding="utf-8"))
    rows = {r["pair"]: r for r in data["results"]["Gb"]}
    lines = []
    for key, label in CONDITIONS:
        cells = []
        for pair, level_pct in COLUMNS:
            lvl = next(l for l in rows[pair]["levels"] if l["level_pct"] == level_pct)
            v = lvl["conditions"][key][score_key]["mean"]
            cells.append(f"{v:.3f}")
        lines.append(f"{label} & " + " & ".join(cells) + r" \\")
    return "\n".join(lines)


def main() -> None:
    print("% Table tab:btcm (Experiment 09a)")
    print(generate(ROOT / "experiments" / "09a_btcm_europarl" / "results-labse.json", "btcm_labse"))
    print("\n% Table tab:cta (Experiment 09b)")
    print(generate(ROOT / "experiments" / "09b_cta_europarl" / "results-labse.json", "cta_labse"))


if __name__ == "__main__":
    main()
