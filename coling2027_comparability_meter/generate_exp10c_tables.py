"""Generate the LaTeX body of Table tab:exp10c_cta and Table tab:exp10c_gbp (Appendix,
Experiment 10c: corpus-level CTA and GBP on the heart-failure ACTER corpus) from
experiments/10c_acter_cta/results-{labse,gemma}.json.

Unlike Experiment 10b (pair-level BTCM/GBP, Appendix~\ref{subapp:exp10b}), all five extractors
feed these corpus-level measures -- Sketch Engine, TBXTools and TermoStat only fail at the
per-document granularity 10b needs, not at the pooled-corpus granularity CTA and corpus GBP use.

Rows are grouped in two nested levels, as in Table tab:exp10b_btcm / tab:exp10b_gbp: track
(LaBSE / EmbeddingGemma) as the outer "mother" row, and (term embedder, term source) as the
inner row -- 3 embedders x 5 sources = 15 rows per track, 30 rows per table.

Usage: python COLING_2027___Comparability_measures_for_ATE/scripts/generate_exp10c_tables.py
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TRACKS = [("experiments/10c_acter_cta/results-labse.json", "LaBSE"),
          ("experiments/10c_acter_cta/results-gemma.json", "EmbeddingGemma")]
EMBEDDERS = [("labse", "LaBSE"), ("mpnet", "mpnet"), ("gemma", "EmbeddingGemma")]
SOURCES = [("yake", "YAKE"), ("se", "Sketch Engine"), ("tbx", "TBXTools"),
           ("dister", "DiSTER"), ("termostat", "TermoStat")]
PAIRS = ("en-fr", "en-nl")


def avg_cond(conds: dict, prefix: str, key: str) -> float | None:
    keys = [k for k in conds if k.startswith(prefix)]
    vals = [conds[k][key] for k in keys if key in conds[k]]
    return sum(vals) / len(vals) if vals else None


def generate(measure_prefix: str) -> str:
    lines = []
    for path, track_label in TRACKS:
        data = json.loads((ROOT / path).read_text(encoding="utf-8"))
        rows = {r["pair"]: r for r in data["results"]["htfl"]}
        lines.append(rf"\multicolumn{{7}}{{l}}{{\textbf{{{track_label} track}}}} \\")
        for emb_key, emb_label in EMBEDDERS:
            for src_key, src_label in SOURCES:
                keyname = f"{measure_prefix}_{src_key}_{emb_key}"
                cells = []
                for pair in PAIRS:
                    conds = rows[pair]["conditions"]
                    full_v = conds["full"].get(keyname)
                    filt_v = avg_cond(conds, "filtered_", keyname)
                    rand_v = avg_cond(conds, "random_", keyname)
                    cells += [f"{full_v:.3f}", f"{filt_v:.3f}", f"{rand_v:.3f}"]
                lines.append(f"{emb_label} embedder, {src_label} & " + " & ".join(cells) + r" \\")
    return "\n".join(lines)


def main() -> None:
    print("% Table tab:exp10c_cta")
    print(generate("cta"))
    print("\n% Table tab:exp10c_gbp")
    print(generate("gbp"))


if __name__ == "__main__":
    main()
