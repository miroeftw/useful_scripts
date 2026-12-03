"""Generate the LaTeX body of Table tab:dictcov (Appendix, Bilingual Dictionaries) from
tools/dict_coverage_results.json.

That file is produced by tools/dict_coverage.py, which reports the mean share of each
side's lemmatised content-word vocabulary that has at least one dictionary entry,
averaged over the ten partitions and, for the non-English (replaced) side, the ten
degradation levels of each group -- mirroring Experiment 04a's mean_coverage. Rerun
tools/dict_coverage.py first if data/cache/vocab/ or data/dictionary/ changes; this
script only reformats its already-computed output into table rows.

Usage: python COLING_2027___Comparability_measures_for_ATE/scripts/generate_dictcov_table.py
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "tools" / "dict_coverage_results.json"

PAIRS = [("en-fr", "EN--FR", "en", "fr"), ("en-nl", "EN--NL", "en", "nl")]
GROUPS = [("Ga", "$G_a$"), ("Gb", "$G_b$"), ("Gc", "$G_c$")]


def main() -> None:
    data = json.loads(RESULTS.read_text(encoding="utf-8"))
    print("% Table tab:dictcov")
    for pair_key, pair_label, lang_a, lang_b in PAIRS:
        for group_key, group_label in GROUPS:
            cov = data[pair_key][group_key]
            en_pct = cov[lang_a] * 100
            other_pct = cov[lang_b] * 100
            print(f"{pair_label} & {group_label} & {en_pct:.1f}\\% & {other_pct:.1f}\\% \\\\")


if __name__ == "__main__":
    main()
