"""F1 of each model on the genus, the parts and the associations, every case counting the same whatever its number of
examples, with 95% bootstrap intervals. From the TOM repository:
python benchmark_f1.py HANDOVER_BUNDLE PART_BUNDLE TYPE_BUNDLE
"""
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

from tom.llm import bench
from tom.model.vocab import associative_type

NONE = ("none", "none of these")
CATEGORY = {"generic": "kind", "partitive": "part", "antonym": "opposition", "causal": "sequential",
            "material_product": "origin", "spatial": "contiguity"}  # the answer that stands for each type
hand, part, typed = (Path(x) for x in sys.argv[1:4])


def best(p: dict) -> str:
    return max(p, key=p.get)


def f1(p: float, r: float) -> float:
    return 2 * p * r / (p + r) if p + r else 0.0


def prf(p, r):
    return p, r, f1(p, r)


def genus(rows):  # rows: case -> [(accepted answers, answer)]; P, R per case, then their means
    out = []
    for its in rows.values():
        ok = sum(a in g and a not in NONE for g, a in its)
        named, there = sum(a not in NONE for _, a in its), sum(not set(g) <= set(NONE) for g, _ in its)
        out.append(prf(ok / max(1, named), ok / max(1, there)))
    return {"genus": tuple(sum(x[k] for x in out) / len(out) for k in range(3))}


def classes(rows):  # every type weighs 1: the counts are shares of their type
    tp, fp = Counter(), Counter()
    for t, its in rows.items():
        for g, a in its:
            if a in g:
                tp[t] += 1 / len(its)
            else:
                fp[a] += 1 / len(its)
    out = {t: prf(tp[t] / (tp[t] + fp[CATEGORY[t]]) if tp[t] else 0.0, tp[t]) for t in rows}
    assoc = [out[t] for t in rows if t not in ("generic", "partitive")]
    return out | {"associations (mean)": tuple(sum(x[k] for x in assoc) / len(assoc) for k in range(3))}


def parts(rows):  # the older relation question: stated parts against associated and generic pairs, half each
    r = sum(a for _, a in rows["part"]) / len(rows["part"])
    wrong = [sum(a for _, a in its) / len(its) for k, its in rows.items() if k != "part"]
    return {"part (relation question)": prf(r / (r + sum(wrong) / len(wrong)) if r else 0.0, r)}


def show(title, data, fn):
    print(title)
    for m, rows in data.items():
        rng, point = random.Random(13), fn(rows)
        boots = [fn({k: rng.choices(v, k=len(v)) for k, v in rows.items()}) for _ in range(500)]
        for k, (p, r, f) in point.items():
            bs = sorted(b[k][2] for b in boots)
            print(f"  {k:26} {m:7} P {100 * p:5.1f}  R {100 * r:5.1f}  F1 {100 * f:5.1f}  "
                  f"[{100 * bs[12]:.1f}, {100 * bs[487]:.1f}]")


def results(bundle):
    return {p.stem.split("-")[1]: {r["id"]: r["answers"] for r in bench.read_results(p) if r.get("answers")}
            for p in sorted(bundle.glob("results-*.jsonl"))}


items = bench.read_items(hand / "items.jsonl.gz")
for task in ("genus", "genus2", "characteristic"):
    data = {}
    for m, said in results(hand).items():
        data[m] = rows = defaultdict(list)
        for i in (i for i in items.values() if i["task"] == task):
            if task != "characteristic" and i["reason"] == "ordinary":
                continue  # the cases TOM hands over
            a = best(next(iter(said[i["id"]].values()))["probabilities"])
            rows[i.get("reason") if task != "characteristic" else i["type"]].append((next(iter(i["gold"].values())), a))
    print({k: len(v) for k, v in next(iter(data.values())).items()})
    show(task, data, genus if task != "characteristic" else classes)

data = defaultdict(lambda: defaultdict(list))
for bundle in (part, typed):
    its = bench.read_items(bundle / "items.jsonl.gz")
    for m, said in results(bundle).items():
        for i, ans in said.items():
            for b, hs in its[i]["handoffs"].items():
                t = hs[0]["type"]
                t = "part" if t == "partitive" else "kind" if t == "generic" else associative_type(t)
                data[m][t].append((t, best(ans[f"relation__{b}"]["probabilities"]) in ("A_part_of_B", "B_part_of_A")))
print({k: len(v) for k, v in next(iter(data.values())).items()})
show("parts, older question", data, parts)
