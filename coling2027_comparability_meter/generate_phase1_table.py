"""Generate the LaTeX rows of Table tab:phase1 (Phase 1 Pearson r, 06z robustness colors)
from experiments/06z_phase1_statistical_summary/results.json, so the paper table can be
regenerated whenever that experiment is rerun instead of hand-transcribed.

Rounding: Python's f"{x:.3f}" rounds the actual binary float, and a value that looks like an
exact .xxx5 in the source JSON is usually not exactly representable in binary -- so some such
values round up and some don't, inconsistently, when a human reads the JSON's decimal digits.
This formats every value through decimal.Decimal(str(x)) with ROUND_HALF_UP instead, which
rounds on the decimal string Python's own repr produces, giving a human-consistent round-half-up
every time (verified against the 90-cell table: -0.1095 -> -0.110, 0.5115 -> 0.512, 0.3085 ->
0.309, 0.9245 -> 0.925, 0.9555 -> 0.956 -- the first and last already matched a plain :.3f, the
middle three did not).

Usage: python COLING_2027___Comparability_measures_for_ATE/scripts/generate_phase1_table.py
"""

from __future__ import annotations

import json
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "experiments" / "06z_phase1_statistical_summary" / "results.json"

GROUPS = ("Ga", "Gb", "Gc")
PAIRS = ("en-fr", "en-nl")

# 06z's row label -> the paper's LaTeX label, in the table's printed order ("MIDRULE" inserts a
# \midrule between blocks, matching the paper's grouping into dictionary / sentence+topic / char).
LABELS: dict[str, str] = {
    "Exp 01 M": r"Exp 01 $M$",
    "Exp 02 M^term": r"Exp 02 $M^{\mathrm{term}}$",
    "Exp 03 M^TF": r"Exp 03 $M^{\mathrm{TF}}$",
    "Exp 03 M^logTF": r"Exp 03 $M^{\mathrm{logTF}}$",
    "Exp 04a M^emb_soft": r"Exp 04a $M^{\mathrm{emb}}_{\mathrm{soft}}$",
    "Exp 04a M^emb_hard (best tau)": r"Exp 04a $M^{\mathrm{emb}}_{\mathrm{hard}}$",
    "Exp 04b M^labse_soft": r"Exp 04b $M^{\mathrm{labse}}$ (LaBSE)",
    "Exp 04b M^labse_soft (gemma)": r"Exp 04b $M^{\mathrm{gemma}}$ (Gemma)",
    "Exp 05 M^topic": r"Exp 05 $M^{\mathrm{topic}}$ (LaBSE)",
    "Exp 05 M^topic (gemma)": r"Exp 05 $M^{\mathrm{topic}}$ (Gemma)",
    "Exp 06a M^chargram_soft": r"Exp 06a $M^{\mathrm{chargram}}_{\mathrm{soft}}$",
    "Exp 06b M^centroid": r"Exp 06b $M^{\mathrm{centroid}}_{\mathrm{chargram}}$",
    "Exp 06c M^ens": r"Exp 06c $M^{\mathrm{ens}}_{\mathrm{chargram}}$",
    "Exp 06d M^centroid_labse": r"Exp 06d $M^{\mathrm{centroid}}_{\mathrm{labse}}$ (LaBSE)",
    "Exp 06d M^centroid_gemma": r"Exp 06d $M^{\mathrm{centroid}}_{\mathrm{gemma}}$ (Gemma)",
}

PAPER_ORDER = [
    "Exp 01 M", "Exp 02 M^term", "Exp 03 M^TF", "Exp 03 M^logTF",
    "Exp 04a M^emb_soft", "Exp 04a M^emb_hard (best tau)", "MIDRULE",
    "Exp 04b M^labse_soft", "Exp 04b M^labse_soft (gemma)",
    "Exp 05 M^topic", "Exp 05 M^topic (gemma)", "MIDRULE",
    "Exp 06a M^chargram_soft", "Exp 06b M^centroid", "Exp 06c M^ens",
    "Exp 06d M^centroid_labse", "Exp 06d M^centroid_gemma",
]


def round_half_up(x: float, places: int = 3) -> str:
    q = Decimal(1).scaleb(-places)
    return str(Decimal(str(x)).quantize(q, rounding=ROUND_HALF_UP))


def color(cell: dict) -> str:
    """Matches the paper's legend: green = CI entirely above 0.93 (robust); orange = shaky
    (CI straddles 0.93); red = fails with CI entirely below 0.93; gray = r < 0.5 (catastrophic)."""
    if not cell["meaningful"]:
        return "gray!35"
    if cell["ci95_lo"] >= 0.93:
        return "green!25"
    if cell["shaky"]:
        return "orange!35"
    return "red!20"


def format_cell(cell: dict) -> str:
    val = round_half_up(cell["pearson_r"])
    col = color(cell)
    text = f"\\textbf{{{val}}}" if col == "green!25" else val
    return f"\\cellcolor{{{col}}}{text}"


def main() -> None:
    data = json.loads(RESULTS.read_text(encoding="utf-8"))
    by_label = {row["label"]: row for row in data["rows"]}

    lines = []
    for key in PAPER_ORDER:
        if key == "MIDRULE":
            lines.append(r"\midrule")
            continue
        row = by_label[key]
        cells = {(c["group"], c["pair"]): c for c in row["cells"]}
        parts = [format_cell(cells[(g, p)]) for g in GROUPS for p in PAIRS]
        lines.append(f"{LABELS[key]} & " + " & ".join(parts) + r" \\")

    print("\n".join(lines))

    summary = data["summary"]
    print(f"\n% shaky_cells={summary['shaky_cells']}  shaky_rate={summary['shaky_rate']:.4f}"
          f"  meaningful_cells={summary['meaningful_cells']}"
          f"  -> \"Of the remaining {summary['meaningful_cells']}, {summary['shaky_cells']}"
          f" ({summary['shaky_rate']*100:.1f}\\%) are fragile.\"")
    print(f"% flagship_min_ci_lo={summary['flagship_min_ci_lo']}"
          f"  flagship_gemma_min_ci_lo={summary['flagship_gemma_min_ci_lo']}")


if __name__ == "__main__":
    main()
