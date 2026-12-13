"""The figures of the paper's section on conformity to ISO 704 (Figure fig:conformity, Table tab:conformity): verdicts and
broken rules, English and French definitions only, over the nine sources (newest `tom conformity` runs), share of the non-conforming definitions from which the
definition rules still read a relation (concept x language; an edge made from that definition, candidates included), and
precision of the OLS generic edges by the verdict of their definition.

Usage, from the TOM root: ./venv/bin/python ../useful_scripts/mdtt2027_tom/conformity_figures.py  (about 5 min, 2 GB)
"""
import glob
import json
from collections import Counter, defaultdict

from tom.config import load_config
from tom.model.concept import concept_key
from tom.relations.extract import latest_relations, live_entries, normalized_runs

SOURCES = "termium ols iate gdt agrovoc termdat franceterme eurovoc gemet".split()
cfg = load_config()


def report(source: str) -> str:
    return sorted(glob.glob(f"data/reports/conformity/{source}/*"))[-1]


# verdicts and codes
verdicts, codes, total = Counter(), defaultdict(Counter), 0
alone = Counter()
for s in SOURCES:
    j = json.load(open(report(s) + "/summary.json"))
    langs = {lang: j["by_lang"][lang] for lang in ("en", "fr") if lang in j["by_lang"]}  # IATE also has "mul" and "la"
    found = {k: sum(x[k] for x in langs.values()) for k in ("unfit", "form", "conforming", "partial")}
    n = sum(x["definitions"] for x in langs.values())
    total += n
    verdicts.update(found)
    print(f"{s:12}{n:>10,} " + "  ".join(f"{k} {100 * v / n:.1f}%" for k, v in found.items()))
    for lang, x in langs.items():
        codes[lang].update(x["codes"])
print(f"all {total:,} " + "  ".join(f"{k} {v:,} ({100 * v / total:.1f}%)" for k, v in verdicts.items()))

# what the rules read from the non-conforming definitions
read, count = Counter(), Counter()
for s in SOURCES:
    unfit: dict[tuple, set] = defaultdict(set)
    for line in open(report(s) + "/findings.jsonl"):
        f = json.loads(line)
        if f["verdict"] == "unfit" and f["lang"] in ("en", "fr"):
            broken = {c["code"] for c in f["codes"] if c["code"][0] == "N"}
            unfit[(f["concept"], f["lang"])] |= broken
            if len(broken) == 1:
                alone.update(broken)
    made = set()
    for line in open(latest_relations(cfg, source=s) / "edges.jsonl"):
        e = json.loads(line)
        rule = e["raw_type"].split(":", 1)[-1]
        if not rule.startswith("R-H"):  # R-H1 links a candidate, not the defined concept
            whole = rule == "R-I5c" or rule.startswith("R-E")  # these edges end at the defined concept
            made.add((e["_to" if whole else "_from"].split("/", 1)[1], e["definition_lang"]))
    for k, cs in unfit.items():
        for c in cs | {"all"}:  # "all": every non-conforming definition
            count[c] += 1
            read[c] += k in made
for c, n in count.most_common():
    print(f"{c:22} en {codes['en'][c]:>8,}  fr {codes['fr'][c]:>8,}  alone {alone[c]:>8,}  read {100 * read[c] / n:.1f}%")

# precision of the OLS generic edges, by verdict
parents, ontology = defaultdict(set), {}
for e in live_entries(normalized_runs(cfg, ["ols"])["ols"]):
    ontology[e.key] = e.scope
    for r in e.relations:
        if r.type.value in ("generic", "broader"):
            parents[e.key].add(concept_key(r.target_source or "ols", r.target))


def ancestors(k: str) -> set[str]:
    seen, todo = set(), list(parents.get(k, ()))
    while todo:
        if (x := todo.pop()) not in seen:
            seen.add(x)
            todo += parents.get(x, ())
    return seen


verdict = {}
for line in open(report("ols") + "/findings.jsonl"):
    f = json.loads(line)
    if f["lang"] == "en" and verdict.get(f["concept"]) != "unfit":
        verdict[f["concept"]] = f["verdict"]
scored, seen = Counter(), set()
for line in open(latest_relations(cfg, source="ols") / "edges.jsonl"):
    e = json.loads(line)
    a, b = (e[x].split("/", 1)[1] for x in ("_from", "_to"))
    if e["type"] != "generic" or e["definition_lang"] != "en" or e.get("target_source_id") == "candidate" \
            or a not in parents or (a, b) in seen:
        continue
    seen.add((a, b))
    v = verdict.get(a, "conforming")
    for g in ("all", v, (ontology[a], v)):
        scored[g, "n"] += 1
        scored[g, "parent"] += b in parents[a]
        scored[g, "ancestor"] += b in parents[a] or b in ancestors(a)
for g in ("all", "unfit", "form", "conforming"):
    n = scored[g, "n"]
    print(f"OLS {g:11} {n:>8,} edges  parent {scored[g, 'parent'] / n:.3f}  or ancestor {scored[g, 'ancestor'] / n:.3f}")
# the same ontologies only (20 unfit edges or more), weighted by their form-only edges
both = [(o, scored[(o, "form"), "n"]) for o in set(ontology.values()) if scored[(o, "form"), "n"] and scored[(o, "unfit"), "n"] >= 20]
n = sum(x for _, x in both)
for v in ("form", "unfit"):
    print(f"same ontologies, {v}: {sum(x * scored[(o, v), 'ancestor'] / scored[(o, v), 'n'] for o, x in both) / n:.3f} ({n:,})")
