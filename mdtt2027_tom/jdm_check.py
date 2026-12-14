"""French relations against JeuxDeMots, the same way for the syntactic analysis and for the language model.

On the pairs whose two terms JeuxDeMots knows: the share it links by a relation of the same family, either way round,
and the share it links in the direction given. "chance" is that share once the second concepts are shuffled within the
family (mean of 20 shuffles): JeuxDeMots is dense, so support means something only above it. Its relations say what is
typical or possible: a missing link is no error. Subtypes it has no relation for (agents, instruments...) are counted
only. Causes, places, materials and opposites need the second index (jdm_typed.sh); without it, kinds and parts only.

From the TOM repository:  python jdm_check.py parsing RUN_DIR...  |  python jdm_check.py llm BUNDLE...
"""
import json
import random
import sys
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

from tom.config import load_config
from tom.lexical.jdm import JeuxDeMots
from tom.model.concept import concept_key
from tom.relations.extract import live_entries, normalized_runs
from tom.relations.lexical_gold import _usable, verdict

MAIN, TYPED = Path("data/lexical/jdm"), Path("data/lexical/jdm-typed")
# family -> JeuxDeMots relations read from the lower end of TOM's edge (effect, content, product) to the upper, and back
FAMILIES = {"cause": ((42, 132), (41, 108)), "place": ((15, 31), (28, 30)), "material": ((50, 54), (51, 53)),
            "opposite": ((7,), (7,))}
EDGE = {"generic": "kind", "instance": "kind", "partitive": "part", "causal": "cause", "container_content": "place",
        "spatial": "place", "action_location": "place", "material_product": "material", "object_material": "material",
        "producer_product": "material", "instrument_product": "material", "antonym": "opposite",
        "contradictory": "opposite"}
PLACE_IS_LOWER = {"action_location"}  # stored place -> action
SYMMETRIC = {"spatial", "antonym", "contradictory"}
ANSWER = {"kind": "kind", "part": "part", "sequential": "cause", "contiguity": "place", "origin": "material",
          "opposition": "opposite"}
jdm = JeuxDeMots.load(MAIN)
typed = JeuxDeMots.load(TYPED) if (TYPED / "jdm.sqlite").exists() else None


@lru_cache(maxsize=500_000)
def nodes(term: str) -> frozenset[int]:
    ids = set(jdm.lookup(term))
    return frozenset(ids | set(typed.lookup(term)) if typed else ids)


@lru_cache(maxsize=500_000)
def up(a: tuple[str, ...], b: tuple[str, ...], family: str) -> bool:
    """Does JeuxDeMots say that a is the lower end and b the upper one?"""
    if family in ("kind", "part"):
        return verdict(jdm, a, b, {"kind": "generic", "part": "partitive"}[family]) in ("confirmed", "ancestor")
    x, y = ({i for t in ts for i in nodes(t)} for ts in (a, b))
    there, back = FAMILIES[family]
    return any(j in y for i in x for t in there for j, w in typed._out(i, t) if w > 0) or \
        any(j in x for i in y for t in back for j, w in typed._out(i, t) if w > 0)


def report(name: str, pairs: dict[str, list[tuple]]) -> None:
    """`pairs`: label -> (lower terms, upper terms, family or None, direction known)."""
    print(f"== {name}")
    print(f"  {'':20}{'pairs':>8}{'known':>8}{'linked':>9}{'chance':>9}{'direction':>11}")
    rng = random.Random(13)
    for label, ps in sorted(pairs.items(), key=lambda x: -len(x[1])):
        family, directed = ps[0][2], ps[0][3]
        if family is None or (family in FAMILIES and typed is None):
            print(f"  {label:20}{len(ps):8}   not checked")
            continue
        known = [(a, b) for a, b, *_ in ps if all(any(nodes(t) for t in x) for x in (a, b))]
        if not known:
            print(f"  {label:20}{len(ps):8}{0:8}")
            continue
        ways = [(up(a, b, family), up(b, a, family)) for a, b in known]
        linked = [w for w in ways if any(w)]
        chance, sample = 0, known if len(known) <= 5000 else rng.sample(known, 5000)
        rounds = 20 if len(sample) < 1000 else 3
        for _ in range(rounds):
            bs = [b for _, b in sample]
            rng.shuffle(bs)
            chance += sum(a != b and (up(a, b, family) or up(b, a, family))
                          for (a, _), b in zip(sample, bs, strict=True))
        way = [w for w in linked if w[0] != w[1]]
        right = f"{sum(w[0] for w in way) / len(way):10.1%}" if directed and way else f"{'-':>10}"
        print(f"  {label:20}{len(ps):8}{len(known):8}{len(linked) / len(known):9.1%}"
              f"{chance / rounds / len(sample):9.1%} {right}")


def parsing(run: Path) -> dict[str, list[tuple]]:
    edges, seen = [], set()
    for line in open(run / "edges.jsonl"):
        e = json.loads(line)
        ends = e["_from"].split("/", 1)[1], e["_to"].split("/", 1)[1]
        if e["definition_lang"] == "fr" and e["type"] != "associative" and (*ends, e["type"]) not in seen:
            seen.add((*ends, e["type"]))
            edges.append((*ends, e["type"]))
    need = {k for a, b, _ in edges for k in (a, b)}
    terms = {}
    if (run / "candidates.jsonl").exists():
        for line in open(run / "candidates.jsonl"):
            c = json.loads(line)
            if c["_key"] in need:
                terms[c["_key"]] = (c["source_concept_id"].rsplit("|", 1)[-1],)
    for source in json.loads((run / "summary.json").read_text())["params"]["sources"]:
        for e in live_entries(normalized_runs(load_config(), [source])[source]):
            if e.key in need or concept_key(source, e.source_concept_id) in need:
                terms[e.key] = tuple(t.term for ls in e.lang_sections if ls.lang == "fr" for t in ls.terms)
    out = defaultdict(list)
    for a, b, t in edges:
        x, y = (tuple(v for v in terms.get(k, ()) if _usable(v)) for k in (a, b))
        if t in PLACE_IS_LOWER:
            x, y = y, x
        out[t].append((x, y, EDGE.get(t), t not in SYMMETRIC))
    return out


def llm(bundle: Path) -> dict[str, list[tuple]]:
    from tom.llm.decide import answers
    out = defaultdict(list)
    for i, choice, _, _ in answers(bundle):
        if i["task"] != "characteristic" or i["lang"] != "fr":
            continue
        a, b = (tuple(t for t in [i["request"]["state"][x]["term"]] if _usable(t)) for x in "AB")
        out[choice].append((a, b, ANSWER.get(choice), False))  # the first question asks no direction
    return out


if __name__ == "__main__":
    for path in map(Path, sys.argv[2:]):
        report(path.name, {"parsing": parsing, "llm": llm}[sys.argv[1]](path))
