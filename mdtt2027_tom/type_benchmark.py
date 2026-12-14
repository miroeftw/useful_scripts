"""A small benchmark of the LLM's type question (which ISO 704 association links A and B) for all four models: pairs
whose type the sources state, balanced by type and source. Run from the TOM repository:

    python type_benchmark.py export data/llm/bench-type-YYYYMMDD
    python type_benchmark.py score  data/llm/bench-type-YYYYMMDD
"""
import json
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

from tom.config import load_config
from tom.llm import gold
from tom.model.vocab import associative_type

# TOM types the sources state, beyond the four of fig:stages
gold.CATEGORIES = ("causal", "spatial", "temporal", "material_product", "producer_product", "instrument_function",
                   "antonym", "sender_object")
SOURCES = ["ols", "agrovoc", "iate", "termdat", "franceterme"]
PER_SET, NONE = 60, 150  # pairs per TOM type, source (OLS: ontology) and language; generic pairs (right answer: none)


def sample(cfg) -> tuple[list[gold.Pair], Counter]:
    pairs, available = gold.typed_pairs(cfg, SOURCES, ["en", "fr"])
    sets = defaultdict(list)
    for p in pairs:
        sets[(p.type, p.group, p.lang)].append(p)
    rng = random.Random(13)
    out = [p for _, ps in sorted(sets.items()) for p in rng.sample(ps, min(PER_SET, len(ps)))]
    return out, Counter({k: len(v) for k, v in sets.items()})


def score(bundle: Path) -> None:
    """Per model: share of right types (the most probable answer, no threshold) per ISO 704 type, and their mean. On
    the pairs with no association (generic links), right is "none"."""
    from tom.llm.bench import read_items, read_results

    items = read_items(bundle / "items.jsonl.gz")
    gold_of = {(i, b): (associative_type(hs[0]["type"]) if hs[0]["type"] != "generic" else "none", item["lang"])
               for i, item in items.items() for b, hs in item["handoffs"].items()}
    res = {}
    for path in sorted(bundle.glob("results-*.jsonl")):
        said, rel = {}, {}
        for r in read_results(path):
            for q, a in (r.get("answers") or {}).items():
                kind, b = q.split("__")
                (said if kind == "associative_type" else rel)[(r["id"], b)] = max(a["probabilities"],
                                                                                 key=a["probabilities"].get)
        n, ok, conf = Counter(), Counter(), Counter()
        for k, (want, lang) in gold_of.items():
            if k not in said:
                n["unanswered"] += 1
                continue
            for c in (want, f"{want}:{lang}"):
                n[c] += 1
                ok[c] += said[k] == want
            conf[want, said[k]] += 1
            n[f"relation:{want}"] += 1
            ok[f"relation:{want}"] += rel[k] == ("associative" if want != "none" else "A_kind_of_B")
        types = [t for t in ("sequential", "origin", "activity", "opposition") if n[t]]
        res[path.stem] = {"mean": sum(ok[t] / n[t] for t in types) / len(types), "unanswered": n["unanswered"],
                          "right": {k: [ok[k], n[k], round(ok[k] / n[k], 3)] for k in sorted(n) if k != "unanswered"},
                          "confusion": {f"{a}->{b}": v for (a, b), v in conf.most_common()}}
        print(path.stem, f"mean over the types {res[path.stem]['mean']:.3f}, unanswered {n['unanswered']}")
        for k, v in res[path.stem]["right"].items():
            print(f"  {k:24} {v[0]:5} / {v[1]:5}  {v[2]:.3f}")
        print("  ", list(res[path.stem]["confusion"].items())[:12])
    (bundle / "score-type.json").write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    cfg = load_config()
    if sys.argv[1] == "count":
        out, sets = sample(cfg)
        for k, v in sorted(sets.items(), key=lambda x: (associative_type(x[0][0]), x[0][0], -x[1])):
            print(associative_type(k[0]), *k, v)
        print(len(out), Counter((associative_type(p.type), p.lang) for p in out))
    elif sys.argv[1] == "export":
        from tom.llm.tasks import export_typed

        out, sets = sample(cfg)
        none = random.Random(13).sample(gold.generic_pairs(cfg, ["ols", "agrovoc"], ["en", "fr"])[0], NONE)
        m = export_typed(cfg, Path(sys.argv[2]), sorted(out + none), {":".join(k): v for k, v in sorted(sets.items())})
        print(m["counts"], m["pairs"])
    else:
        score(Path(sys.argv[2]))
