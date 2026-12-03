"""Generate the LaTeX rows of Table tab:phase1full (Appendix: every Phase 1 cell, with its
95% Fisher-z confidence interval) from experiments/06z_phase1_statistical_summary/results.json.

This appendix table was never regenerated when generate_phase1_table.py's correction pass fixed
the main-text Table tab:phase1 -- it still held stale pre-06z numbers (e.g. Exp 06a Gc EN-NL was
0.235, not the current 0.135; Exp 01's Gb/Gc EN-FR/EN-NL cells were all off by ~0.003-0.015). This
script is the single source for both tables now: same row set, mapped to this table's own simpler
row labels (no subscripted LaTeX macros, since this table has no color legend to match).

Rounding: same round-half-up-on-the-decimal-string convention as generate_phase1_table.py, applied
to the point estimate and both CI bounds independently.

Usage: python COLING_2027___Comparability_measures_for_ATE/scripts/generate_phase1_full_table.py
"""

from __future__ import annotations

import json
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "experiments" / "06z_phase1_statistical_summary" / "results.json"

GROUPS = ("Ga", "Gb", "Gc")
PAIRS = ("en-fr", "en-nl")

# 06z's row label -> this table's own row label, in the table's printed order.
ROWS: list[tuple[str, str]] = [
    ("Exp 01 M", "Exp 01 $M$"),
    ("Exp 02 M^term", r"Exp 02 $M^{\mathrm{term}}$"),
    ("Exp 03 M^TF", r"Exp 03 $M^{\mathrm{TF}}$"),
    ("Exp 03 M^logTF", r"Exp 03 $M^{\mathrm{logTF}}$"),
    ("Exp 04a M^emb_soft", "Exp 04a soft"),
    ("Exp 04a M^emb_hard (best tau)", r"Exp 04a hard (best $\tau$)"),
    ("Exp 04b M^labse_soft", "Exp 04b LaBSE"),
    ("Exp 05 M^topic", "Exp 05 LaBSE"),
    ("Exp 06a M^chargram_soft", "Exp 06a"),
    ("Exp 06b M^centroid", "Exp 06b"),
    ("Exp 06c M^ens", "Exp 06c"),
    ("Exp 06d M^centroid_labse", "Exp 06d LaBSE"),
    ("Exp 04b M^labse_soft (gemma)", "Exp 04b Gemma"),
    ("Exp 05 M^topic (gemma)", "Exp 05 Gemma"),
    ("Exp 06d M^centroid_gemma", "Exp 06d Gemma"),
]


def round_half_up(x: float, places: int = 3) -> str:
    q = Decimal(1).scaleb(-places)
    return str(Decimal(str(x)).quantize(q, rounding=ROUND_HALF_UP))


def format_cell(cell: dict) -> str:
    r = round_half_up(cell["pearson_r"])
    lo = round_half_up(cell["ci95_lo"])
    hi = round_half_up(cell["ci95_hi"])
    return f"{r} [{lo}, {hi}]"


def main() -> None:
    data = json.loads(RESULTS.read_text(encoding="utf-8"))
    by_label = {row["label"]: row for row in data["rows"]}

    lines = []
    for key, label in ROWS:
        row = by_label[key]
        cells = {(c["group"], c["pair"]): c for c in row["cells"]}
        parts = [format_cell(cells[(g, p)]) for g in GROUPS for p in PAIRS]
        lines.append(f"{label} & " + " & ".join(parts) + r" \\")

    print("\n".join(lines))

    summary = data["summary"]
    print(f"\n% meaningful_cells={summary['meaningful_cells']}  "
          f"below_0.5={90 - summary['meaningful_cells']}  "
          f"shaky_cells={summary['shaky_cells']}  shaky_rate={summary['shaky_rate']:.4f}"
          f" -> \"{90 - summary['meaningful_cells']} have a correlation below 0.5 and are excluded"
          f" from the fragility count, and {summary['shaky_cells']} of the remaining"
          f" {summary['meaningful_cells']} are fragile.\"")


if __name__ == "__main__":
    main()
