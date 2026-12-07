"""The LLM stage's French answers checked against JeuxDeMots, as `tom eval-lexical` checks the rules' edges.

For each French benchmark item (AGROVOC, EuroVoc; DOID is English only) and each answerer (the gold, the rules,
each model), every hierarchical answer (A kind of / part of / instance of B, either direction; a genus choice)
gets JeuxDeMots's verdict (tom/relations/lexical_gold.py): coverage = both terms known; supported = confirmed or
ancestor, of the covered. The relation model is also counted above its frozen gate threshold (configs/llm_gate.yaml),
and the T3 pilot's confirmed / rejected rule edges are checked the same way.

    ./venv/bin/python ../useful_scripts/mdtt2027_tom/llm_vs_jdm.py      # from the TOM repo
"""
from __future__ import annotations

import gzip
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from tom.lexical.jdm import JeuxDeMots
from tom.llm.bench import _temper
from tom.llm.tasks import load_gate
from tom.relations.lexical_gold import verdict

LLM = Path("data/llm")
BENCHES = ["bench-agrovoc-20261023", "bench-eurovoc-20261029"]
MODELS = {"pplx": "results-pplx-flash-t4.jsonl", "d3": "results-d3-d3-flash.jsonl",
          "onejev": "results-onejev-OneJev1.6-9B.jsonl", "nimble": "results-nimble-Bespoke-Nimble-9B-v2.jsonl"}
# relation class -> (type, A is the lower concept)
HIER = {"A_kind_of_B": ("generic", True), "B_kind_of_A": ("generic", False), "A_part_of_B": ("partitive", True),
        "B_part_of_A": ("partitive", False), "A_instance_of_B": ("generic", True),
        "B_instance_of_A": ("generic", False)}
NONE = "none of these"
T3_RUN = Path("data/relations/llm-t3-20261102T073553Z")


def items(bundle: str) -> list[dict]:
    with gzip.open(LLM / bundle / "items.jsonl.gz", "rt") as f:
        return [i for i in map(json.loads, f) if i["lang"] == "fr"]


def results(bundle: str, name: str) -> dict[str, dict]:
    p = LLM / bundle / name
    return {r["id"]: r for r in map(json.loads, open(p))} if p.exists() else {}


def choice(answer: dict | None, temp: float = 1.0) -> tuple[str, float] | None:
    probs = (answer or {}).get("probabilities") or {}
    total = sum(probs.values())
    if total <= 0:
        return None
    dist = _temper({k: v / total for k, v in probs.items()}, temp)
    best = max(dist, key=dist.get)
    return best, dist[best]


def ratios(c: Counter) -> str:
    n = sum(c.values())
    known = n - c["unknown"]
    if not known:
        return f"{n:>6} answers, none covered"
    sup = (c["confirmed"] + c["ancestor"]) / known
    rest = "  ".join(f"{v} {c[v] / known:.0%}" for v in ("confirmed", "ancestor", "reversed", "sibling", "refuted",
                                                          "unrelated"))
    return f"{n:>6} answers, covered {known:>4} ({known / n:.0%}), supported {sup:.0%}  |  {rest}"


def main() -> None:
    jdm = JeuxDeMots.load(Path("data/lexical/jdm"))
    gate = load_gate("relation")["languages"]["fr"]
    temp, thr = gate["temperature"], gate["threshold"]
    print(f"JeuxDeMots |w| >= {jdm.min_weight}; relation gate FR: temperature {temp}, threshold {thr}\n")
    out: dict = {}
    for bundle in BENCHES:
        its = items(bundle)
        res = {m: results(bundle, f) for m, f in MODELS.items()}
        genus: dict[str, Counter] = defaultdict(Counter)
        rel: dict[str, Counter] = defaultdict(Counter)
        recall: dict[str, Counter] = defaultdict(Counter)  # pairs JDM supports (as gold states them): who says so
        for it in its:
            if it["task"] == "genus":
                a = it["request"]["state"]["term"]
                answers = {"gold": next((g for g in it["gold"]["genus"] if g != NONE), None),
                           "rules": it["rules"]["genus"]}
                for m, r in res.items():
                    c = choice((r.get(it["id"]) or {}).get("answers", {}).get("genus"))
                    answers[m] = c[0] if c else None
                    if c and c[1] >= 0.7:
                        answers[f"{m}≥0.7"] = c[0]
                for who, b in answers.items():
                    if b and b != NONE:
                        genus[who][verdict(jdm, [a], [b], "generic")] += 1
                continue
            st = it["request"]["state"]
            a = st["A"]["term"]
            for bid, cand in st["candidates"].items():
                b = cand["term"]
                q = f"relation__{bid}"
                gold = it["gold"].get(q) or []
                answers = {"gold": gold[0] if gold and gold[0] in HIER else None, "rules": it["rules"].get(q)}
                for m, r in res.items():
                    ans = (r.get(it["id"]) or {}).get("answers", {}).get(q)
                    c = choice(ans)
                    answers[m] = c[0] if c else None
                    if m == "onejev" and (c := choice(ans, temp)) and c[1] >= thr:
                        answers["onejev≥gate"] = c[0]
                verdicts = {}
                for who, cls in answers.items():
                    if cls in HIER:
                        kind, a_low = HIER[cls]
                        lo, hi = (a, b) if a_low else (b, a)
                        verdicts[who] = verdict(jdm, [lo], [hi], kind)
                        rel[who][verdicts[who]] += 1
                # recall: the gold pair is a hierarchy JDM supports -> did the answerer give a hierarchy that JDM
                # also supports (same direction)?
                if verdicts.get("gold") in ("confirmed", "ancestor"):
                    for who in answers:
                        if who != "gold":
                            recall[who]["found" if verdicts.get(who) in ("confirmed", "ancestor") else "missed"] += 1
        out[bundle] = {"genus": genus, "relation": rel, "recall": recall}
        print(f"== {bundle}, French")
        print("  genus (the chosen option as the genus):")
        for who, c in genus.items():
            print(f"    {who:12} {ratios(c)}")
        print("  relation (hierarchical answers):")
        for who, c in rel.items():
            print(f"    {who:12} {ratios(c)}")
        print("  pairs whose gold hierarchy JDM supports: share each answerer finds (supported by JDM too):")
        for who, c in recall.items():
            n = c["found"] + c["missed"]
            print(f"    {who:12} {c['found']}/{n} ({c['found'] / n:.0%})" if n else f"    {who:12} -")
        print()

    # T3 pilot: the rule edges as `tom llm import-t3` judged them (the run the paper reports)
    terms: dict[str, str] = {}
    with gzip.open(LLM / "t3-pilot-20261030" / "items.jsonl.gz", "rt") as f:
        for it in map(json.loads, f):
            if it["lang"] == "fr":
                st = it["request"]["state"]
                terms[it["concept"]] = st["A"]["term"]
                terms.update({c["key"]: st["candidates"][b]["term"] for b, c in it["candidates"].items()})
    by: dict[str, Counter] = defaultdict(Counter)
    for v in map(json.loads, open(T3_RUN / "verdicts.jsonl")):
        if v["lang"] != "fr" or v["type"] not in ("generic", "partitive"):
            continue
        label = f"{v['type']}:{v['verdict']}" + (f" ({v['reason']})" if v.get("reason") else "")
        by[label][verdict(jdm, [terms[v["from"]]], [terms[v["to"]]], v["type"])] += 1
    print(f"== T3 pilot ({T3_RUN.name}), French: weak rule edges by verdict")
    for k in sorted(by):
        print(f"    {k:40} {ratios(by[k])}")
    json.dump({**{b: {k: {w: dict(c) for w, c in v.items()} for k, v in d.items()} for b, d in out.items()},
               "t3": {k: dict(v) for k, v in by.items()}}, sys.stderr, ensure_ascii=False)


if __name__ == "__main__":
    main()
