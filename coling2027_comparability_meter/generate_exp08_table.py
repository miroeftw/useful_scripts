"""Generate the LaTeX body of Table tab:exp08 (Appendix: the four pairing algorithms on the
full grid -- all 3 groups x 3 levels x 2 pairs -- with LaBSE, AUC-ROC and retention at eta=0.80)
from experiments/08_ot_adjuster/results-labse.json.

Rows are grouped in three nested levels, per the appendix's table convention: language pair
(EN-FR block first, then EN-NL) as the outermost block, degradation level (N50/N70/N90) as the
"mother" row within each pair block, and group (Ga/Gb/Gc) as the inner row.

Earlier versions of this table only reported a 3-column slice (Ga N50 / Gb N50 / Gb N90,
EN-FR only) and had drifted from the results file in several Gb N50 cells (AUC off by up to
0.0004, retention off by up to 0.1 point). This script now covers the full grid and is the
source of truth.

Usage: python COLING_2027___Comparability_measures_for_ATE/scripts/generate_exp08_table.py
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "experiments" / "08_ot_adjuster" / "results-labse.json"

GROUPS = ("Ga", "Gb", "Gc")
LEVELS = (50, 70, 90)
PAIRS = (("en-fr", "English--French"), ("en-nl", "English--Dutch"))
ALGORITHMS = ("greedy", "hungarian", "sinkhorn", "margin")
ETA = 0.80


def main() -> None:
    data = json.loads(RESULTS.read_text(encoding="utf-8"))
    results = data["results"]

    lines = []
    for pair, pair_label in PAIRS:
        lines.append(rf"\multicolumn{{9}}{{l}}{{\textbf{{{pair_label}}}}} \\")
        for level_pct in LEVELS:
            lines.append(rf"\multicolumn{{9}}{{l}}{{\textit{{$N_{{{level_pct}}}$}}}} \\")
            for group in GROUPS:
                row = next(r for r in results[group] if r["pair"] == pair)
                lvl = next(l for l in row["levels"] if l["level_pct"] == level_pct)
                cells = []
                for algo in ALGORITHMS:
                    m = lvl["methods"][algo]
                    auc = m["auc_roc"]["mean"] if m["auc_roc"] is not None else None
                    eta_row = next(e for e in m["eta_table"] if abs(e["eta"]["mean"] - ETA) < 1e-9)
                    ret = eta_row["retention"]["mean"] * 100
                    cells.append((f"{auc:.4f}" if auc is not None else "n/a", f"{ret:.1f}"))
                label = f"$G_{{{group[1].lower()}}}$"
                row_str = " & ".join(f"{a} & {r}" for a, r in cells)
                lines.append(f"{label} & {row_str} \\\\")

    print("\n".join(lines))


if __name__ == "__main__":
    main()
