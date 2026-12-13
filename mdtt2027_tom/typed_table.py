"""LaTeX of the paper's Figure fig:stages and Table tab:typed-sources, from `tom llm score-typed --out f.json`.

Usage, from the TOM root: python3 ../useful_scripts/mdtt2027_tom/typed_table.py data/rebuild/<run>/figures/score-typed.json
"""
import json
import sys
from statistics import mean

CATEGORIES = {"generic": "Generic", "partitive": "Partitive", "causal": "Causal", "spatial": "Spatial",
              "material_product": "Material--product"}
NAMES = {"fbbt": "FBbt", "wbbt": "WBbt", "agrovoc": "AGROVOC", "eurovoc": "EuroVoc", "foodon": "FoodOn", "poro": "PORO"}
STAGES = ("rules", "syntactic", "llm")


def name(s: str) -> str:
    if s == "other sources":
        return "Other sources"
    group, _, lang = s.partition(":")
    return NAMES.get(group, group.upper()) + (f" ({lang.upper()})" if lang else "")


def line(label: str, pairs: int, f1: list[float]) -> str:
    return f"    {label} & {pairs:,} & " + " & ".join(f"{x:.2f}" for x in f1) + r" \\"


scores = json.load(open(sys.argv[1]))
for stage in STAGES:
    print(stage, " ".join(f"({i},{v[stage]['f1']:.3f})" for i, v in enumerate(scores["sources"].values(), 1)))
blocks = []
for c, sources in scores["per_source"].items():
    rows = [rf"    \multicolumn{{5}}{{@{{}}l}}{{\emph{{{CATEGORIES[c]}}}}} \\"]
    if c == "generic":
        onto = [v for s, v in sources.items() if ":" not in s]
        sources = {s: v for s, v in sources.items() if ":" in s}
        rows.append(line(f"{len(onto)} ontologies (mean)", sum(v["pairs"] for v in onto),
                         [mean(v[s]["f1"] for v in onto) for s in STAGES]))
    blocks.append(rows + [line(name(s), v["pairs"], [v[x]["f1"] for x in STAGES]) for s, v in sources.items()])
head = [r"  \begin{tabular}[t]{@{}lrrrr@{}}", r"    \toprule", r"    Source & Pairs & Rules & + synt. & + LLM \\",
        r"    \midrule"]
for part in (blocks[1:2], blocks[:1] + blocks[2:]):
    print("\n".join(head + ("\n    \\addlinespace\n".join("\n".join(b) for b in part)).split("\n")
                    + [r"    \bottomrule", r"  \end{tabular}"]))
