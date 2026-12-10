"""Share of DOID's syntactic-analysis edges (both ends DOID concepts; defined concept with at least one restriction; one per pair) whose target its curators state as a restriction
(paper, syntactic analysis: "On DOID, x% of the plain associations name a target that its curators state, against y%
of the typed edges"). Usage, from the TOM root: ./venv/bin/python ../useful_scripts/mdtt2027_tom/doid_stated.py RUN"""
import json
import sys
from collections import Counter, defaultdict

from tom.config import load_config
from tom.model.concept import concept_key
from tom.relations.evaluate import _OWL, _SUBCLASS, _singular
from tom.relations.extract import live_entries, normalized_runs
from tom.relations.rules import canon

cfg = load_config()
run = sys.argv[1]
doid = {e.key for e in live_entries(normalized_runs(cfg, ["ols"])["ols"]) if e.scope == "doid"}
raw = sorted((cfg.raw_dir / "ols").glob("*/doid/en"))[-1]
gold = defaultdict(set)
for f in sorted(raw.glob("classes-*.json")):
    for e in json.load(open(f))["elements"]:
        linked = e.get("linkedEntities") or {}
        sups = e.get(_SUBCLASS)
        for s in sups if isinstance(sups, list) else [sups]:
            if isinstance(s, dict) and isinstance(t := s.get(_OWL + "someValuesFrom"), str) \
                    and (lab := (linked.get(t) or {}).get("label")) and s.get(_OWL + "onProperty"):
                gold[concept_key("ols", e["iri"])].add(_singular(canon(lab[0])))
c, seen = Counter(), set()
for line in open(cfg.data_dir_path / "relations" / run / "edges.jsonl"):
    e = json.loads(line)
    a, b = e["_from"].split("/", 1)[1], e["_to"].split("/", 1)[1]
    if a not in doid or b not in doid:
        continue
    k = b if e.get("direction") == "down" else a  # the defined concept
    kind = "plain" if e.get("raw_type", "").endswith(":S-A2") else "typed" if ":S-A1" in e.get("raw_type", "") else None
    if kind and k in gold and (kind, a, b) not in seen:  # concepts with at least one restriction  # one count per concept pair (an edge can repeat across definitions)
        seen.add((kind, a, b))
        c[kind] += 1
        c[kind + "_stated"] += _singular(canon(e["matched_term"])) in gold.get(k, ())
for k in ("typed", "plain"):
    print(k, c[k], c[k + "_stated"], round(100 * c[k + "_stated"] / c[k], 1))
