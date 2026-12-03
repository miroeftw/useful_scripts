"""Generate the LaTeX rows of Tables tab:exp10a (LaBSE precision@100), tab:exp10a_f1 (LaBSE
F1@200) and tab:exp10a_gemma (EmbeddingGemma precision@100) from experiments/10a_acter_ate/
results-{labse,gemma}.json.

Each cell averages a metric over the four eta thresholds (filtered/random) or is read directly
(full), and over both language sides of the pair. Verified against the prose summary numbers in
Section~\ref{subsec:res_phase3} (e.g. YAKE 0.331/0.311, TermoStat 0.545/0.484 pooled over pairs).

Usage: python COLING_2027___Comparability_measures_for_ATE/scripts/generate_exp10a_tables.py
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ETAS = ["eta073", "eta075", "eta077", "eta079"]
EXTRACTORS = [("yake", "YAKE"), ("se", "Sketch Engine"), ("tbxtools", "TBXTools"),
              ("dister", "DiSTER"), ("termostat", "TermoStat")]
PAIRS = ("en-fr", "en-nl")


def _metric(ext_entry: dict, side: str, k_key: str, metric: str) -> float | None:
    if side not in ext_entry or k_key not in ext_entry[side]:
        return None
    return ext_entry[side][k_key][metric]


def _avg(row: dict, extractor: str, condition_prefix: str, k_key: str, metric: str,
         la: str, lb: str, over_etas: bool) -> float | None:
    vals: list[float] = []
    if over_etas:
        # LaBSE conditions are named by eta threshold (filtered_eta073, ...); the EmbeddingGemma
        # track instead matches LaBSE's exact per-pair document counts and names conditions by
        # that count (filtered_n012, ...), since the two encoders are on different raw-score
        # scales (Appendix~\ref{subapp:exp10}). Either way there are exactly four thresholds.
        keys = [k for k in row["conditions"] if k.startswith(f"{condition_prefix}_")]
    else:
        keys = [condition_prefix]
    for key in keys:
        cond = row["conditions"].get(key)
        if not cond or extractor not in cond:
            continue
        for side in (la, lb):
            v = _metric(cond[extractor], side, k_key, metric)
            if v is not None:
                vals.append(v)
    return sum(vals) / len(vals) if vals else None


def generate(results_path: Path, k_key: str, metric: str) -> str:
    data = json.loads(results_path.read_text(encoding="utf-8"))
    rows = {r["pair"]: r for r in data["results"]["htfl"]}
    lines = []
    for key, label in EXTRACTORS:
        cells = []
        for pair in PAIRS:
            la, lb = pair.split("-")
            row = rows[pair]
            filt = _avg(row, key, "filtered", k_key, metric, la, lb, over_etas=True)
            rand = _avg(row, key, "random", k_key, metric, la, lb, over_etas=True)
            full = _avg(row, key, "full", k_key, metric, la, lb, over_etas=False)
            cells += [filt, rand, full]
        cells_str = " & ".join(f"{v:.3f}" for v in cells)
        lines.append(f"{label} & {cells_str} \\\\")
    return "\n".join(lines)


def main() -> None:
    labse = ROOT / "experiments" / "10a_acter_ate" / "results-labse.json"
    gemma = ROOT / "experiments" / "10a_acter_ate" / "results-gemma.json"

    print("% Table tab:exp10a (LaBSE, precision@100)")
    print(generate(labse, "k100", "P"))
    print("\n% Table tab:exp10a_f1 (LaBSE, F1@200)")
    print(generate(labse, "k200", "F1"))
    print("\n% Table tab:exp10a_gemma (EmbeddingGemma, precision@100)")
    print(generate(gemma, "k100", "P"))


if __name__ == "__main__":
    main()
