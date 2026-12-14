"""A small benchmark of the LLM's relation question on part-whole pairs the sources state, for all four models. The
false "part of" answers are counted on the associated and generic pairs of type_benchmark.py's bundle, asked the same
question. From the TOM repository: python part_benchmark.py export BUNDLE | score BUNDLE TYPE_BUNDLE
"""
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

from tom.config import load_config
from tom.llm import gold
from tom.llm.tasks import export_typed

PER_SET = 25  # pairs per source (OLS: ontology) and language
PART = ("A_part_of_B", "B_part_of_A")
# OLS only: A is the concept the ontology states the relation on. Elsewhere A is the concept whose definition names B,
# whichever end the source states
DIRECTION = {"BFO_0000050": "A_part_of_B", "BFO_0000051": "B_part_of_A", "RO_0002180": "B_part_of_A"}


def answers(bundle: Path):
    """model -> [(gold type, the part answer expected (OLS), the model's most probable relation, source, language)]"""
    from tom.llm.bench import read_items, read_results

    items, out = read_items(bundle / "items.jsonl.gz"), {}
    for path in sorted(bundle.glob("results-*.jsonl")):
        rows = out[path.stem.split("-")[1]] = []
        for r in read_results(path):
            for b, hs in items[r["id"]]["handoffs"].items():
                p = r["answers"][f"relation__{b}"]["probabilities"]
                rows.append((hs[0]["type"], DIRECTION.get(hs[0]["property"]), max(p, key=p.get), items[r["id"]]["lang"]))
    return out


if sys.argv[1] == "score":
    parts, others = answers(Path(sys.argv[2])), answers(Path(sys.argv[3]))
    for m, rows in parts.items():
        right = sum(a in PART for _, _, a, _ in rows)
        ends = [a == want for _, want, a, _ in rows if want and a in PART]
        fr = [a in PART for *_, a, lang in rows if lang == "fr"]
        false = {k: [a in PART for t, _, a, _ in others.get(m, []) if (t == "generic") == (k == "generic")]
                 for k in ("associated", "generic")}
        print(f"{m:7} n {len(rows)} right {right / len(rows):.1%} (FR {sum(fr)}/{len(fr)}), right way round {sum(ends)}/{len(ends)}; said "
              "part of: " + ", ".join(f"{k} {sum(v)}/{len(v)} = {sum(v) / max(1, len(v)):.1%}" for k, v in false.items())
              + f"; answers {Counter(a for *_, a, _ in rows).most_common(6)}")
    sys.exit()

cfg = load_config()
gold.CATEGORIES = ("partitive",)
sets = defaultdict(list)
for p in gold.typed_pairs(cfg, ["ols", "agrovoc", "iate", "termdat"], ["en", "fr"])[0]:
    if p.type == "partitive":
        sets[(p.type, p.group, p.lang)].append(p)
rng = random.Random(13)
out = [p for _, ps in sorted(sets.items()) for p in rng.sample(ps, min(PER_SET, len(ps)))]
print(len(out), "pairs of", sum(map(len, sets.values())), Counter(p.lang for p in out), len(sets), "sets")
if sys.argv[1] == "export":
    m = export_typed(cfg, Path(sys.argv[2]), sorted(out), {":".join(k): len(v) for k, v in sorted(sets.items())})
    print(m["counts"], m["pairs"])
