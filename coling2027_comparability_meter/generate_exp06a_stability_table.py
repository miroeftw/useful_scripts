"""Generate the LaTeX rows of Table tab:exp06a_stability (Appendix: the character n-gram
max-cosine measure's stability sweep, pooled Pearson r with gold at four per-level document
sample sizes, for every degradation group and language pair) from
experiments/06a_chargram_max/results.json's `stability` field.

This script is the source of truth for that table, so it never drifts from the results file.

Usage: python COLING_2027___Comparability_measures_for_ATE/scripts/generate_exp06a_stability_table.py
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "experiments" / "06a_chargram_max" / "results.json"

GROUPS = ("Ga", "Gb", "Gc")
PAIRS = (("en-fr", "EN--FR"), ("en-nl", "EN--NL"))
SAMPLES = (1000, 2000, 5000, 10000)


def main() -> None:
    data = json.loads(RESULTS.read_text(encoding="utf-8"))
    results = data["results"]

    lines = []
    for group in GROUPS:
        for pair_key, pair_label in PAIRS:
            row = next(r for r in results[group] if r["pair"] == pair_key)
            by_sample = {s["sample"]: s["pearson_r"] for s in row["stability"]}
            cells = [f"{by_sample[s]:.3f}" for s in SAMPLES]
            delta = by_sample[SAMPLES[-1]] - by_sample[SAMPLES[0]]
            lines.append(
                f"$G_{{{group[-1].lower()}}}$ & {pair_label} & "
                + " & ".join(cells)
                + f" & {delta:+.3f}" + r" \\"
            )

    print("\n".join(lines))


if __name__ == "__main__":
    main()
