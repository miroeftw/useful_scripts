"""Generate the LaTeX body of Table tab:exp07 (Appendix: greedy extraction AUC-ROC for both
encoders, Ga/Gb only) from experiments/07_greedy_adjuster/results-{labse,gemma}.json.

AUC-ROC is undefined on Gc by construction (every Gc pair is non-parallel, so there is no
positive class to rank against), so Gc has no row here -- see the prose instead. Retention is
not reported in this table either: Figure fig:exp07_eta (generate_exp07_eta_figure.py) covers
retention for both encoders across the full eta sweep, including Gc, making a eta=0.80-only
column here redundant.

Rows are grouped with level (N50/N70/N90) as the outer "mother" row and group (Ga/Gb) as the
inner row, per the appendix's table convention.

This table was hand-transcribed and had drifted from the current results file in several
cells (e.g. Gb N70 EN-NL retention was 34.5, the file gives 34.44 -> 34.4). This script is now
the source of truth for the AUC-ROC numbers that remain.

Usage: python COLING_2027___Comparability_measures_for_ATE/scripts/generate_exp07_table.py
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RESULTS = {"labse": ROOT / "experiments" / "07_greedy_adjuster" / "results-labse.json",
           "gemma": ROOT / "experiments" / "07_greedy_adjuster" / "results-gemma.json"}

GROUPS = ("Ga", "Gb")
LEVELS = (50, 70, 90)
PAIRS = ("en-fr", "en-nl")


def auc_for(results: dict, group: str, pair: str, level_pct: int) -> float:
    row = next(r for r in results[group] if r["pair"] == pair)
    lvl = next(l for l in row["levels"] if l["level_pct"] == level_pct)
    return lvl["auc_roc"]["mean"]


def main() -> None:
    results = {enc: json.loads(path.read_text(encoding="utf-8"))["results"]
               for enc, path in RESULTS.items()}

    lines = []
    for level_pct in LEVELS:
        lines.append(rf"\multicolumn{{5}}{{l}}{{\textbf{{$N_{{{level_pct}}}$}}}} \\")
        for group in GROUPS:
            cells = []
            for enc in ("labse", "gemma"):
                for pair in PAIRS:
                    cells.append(f"{auc_for(results[enc], group, pair, level_pct):.4f}")
            label = f"$G_{{{group[1].lower()}}}$"
            lines.append(f"{label} & " + " & ".join(cells) + r" \\")

    print("\n".join(lines))


if __name__ == "__main__":
    main()
