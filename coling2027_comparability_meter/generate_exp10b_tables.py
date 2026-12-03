"""Generate the LaTeX body of Table tab:exp10b_btcm and Table tab:exp10b_gbp (Appendix,
Experiment 10b: pair-level BTCM and GBP on the heart-failure ACTER corpus) from
experiments/10b_acter_btcm/results-{labse,gemma}.json.

Only YAKE and DiSTER feed these two measures -- see the prose in subapp:exp10b for why
Sketch Engine, TBXTools and TermoStat cannot (no per-document term lists).

Rows are grouped in two nested levels: track (LaBSE / EmbeddingGemma -- the document encoder
that built the Filtered/Random/Full conditions, Appendix~\ref{app:phase3}) as the outer
"mother" row, and (term embedder, term source) as the inner row -- 3 embedders x 2 sources = 6
rows per track, 12 rows per table.

"Filtered" and "Random" average over the four eta/count conditions (filtered_etaXXX or
filtered_nXXX, depending on the track's own indexing -- see Appendix~\ref{subapp:exp10}); "Full"
is the single unfiltered-corpus condition. All three values are track-dependent (unlike
Experiments 09a/09b's true_parallel/nonparallel, ACTER has no label-based reference condition,
so even "Full" depends on which track's one-to-one document pairing was used).

Usage: python COLING_2027___Comparability_measures_for_ATE/scripts/generate_exp10b_tables.py
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TRACKS = [("experiments/10b_acter_btcm/results-labse.json", "LaBSE"),
          ("experiments/10b_acter_btcm/results-gemma.json", "EmbeddingGemma")]
EMBEDDERS = [("labse", "LaBSE"), ("mpnet", "mpnet"), ("gemma", "EmbeddingGemma")]
SOURCES = [("", "YAKE"), ("dister_", "DiSTER")]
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
                keyname = f"{measure_prefix}_{src_key}{emb_key}"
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
    print("% Table tab:exp10b_btcm")
    print(generate("btcm"))
    print("\n% Table tab:exp10b_gbp")
    print(generate("gbp"))


if __name__ == "__main__":
    main()
