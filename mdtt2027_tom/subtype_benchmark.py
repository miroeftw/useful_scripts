"""A benchmark of the second step of the characteristic question: the ISO 704 type of the association being known, which
of its subtypes links A and B, and which of the two plays which role. Pairs: the associations of handover_benchmark.py
(untyped characteristics), then those of type_benchmark.py (stated by the sources, B named in A's definition), up to
PER_SUBTYPE per subtype. Not testable, no source states them: the subtypes of opposition ("antonym" covers contraries
and negations), instrumental and interactional. From the TOM repository:

    python subtype_benchmark.py export BUNDLE HANDOVER_BUNDLE TYPE_BUNDLE
    python subtype_benchmark.py score  BUNDLE HANDOVER_BUNDLE
"""
import gzip
import json
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

from tom.config import load_config
from tom.llm import bench
from tom.llm.tasks import _finish
from tom.model import concept_key
from tom.model.vocab import associative_type
from tom.relations.extract import live_entries, normalized_runs

PER_SUBTYPE = 150
# subtype -> (what the `_from` end is, what the `_to` end is), as tom/model/vocab.py RELATIONS; one statement when
# symmetric (None)
ROLES = {
    "accessory": ("an accessory", "the device it equips"),
    "attachment": ("a part that connects to or is mounted on something", "what it is connected to"),
    "container_content": ("what is located or contained", "the place or container it is in"),
    "object_material": ("an object", "the material found in it or on it"),
    "material_state": ("a state or property", "the material or thing that has it"),
    "ownership": ("what is owned", "its owner"),
    "rank": ("the lower level", "the higher level"),
    "temporal": ("what comes later or during", "the earlier event or the period"),
    "spatial": ("an object", "another object it is next to, above, around or along"),
    "causal": ("the effect, result or symptom", "its cause"),
    "development": ("the later stage", "the earlier stage it develops from"),
    "action_agent": ("who or what does the action", "the action"),
    "action_object": ("what the action works on or makes", "the action"),
    "instrument_function": ("the tool used", "the action or function it serves"),
    "action_method": ("the method followed", "the action"),
    "action_location": ("the place where it happens", "the action or event"),
    "action_purpose": ("the purpose", "the action"),
    "action_beneficiary": ("who benefits", "the action"),
    "action_patient": ("who or what undergoes it", "the action"),
    "producer_product": ("the product", "its maker or producer"),
    "material_product": ("the product", "the raw material or source it comes from"),
    "instrument_product": ("the product", "the tool that makes it"),
    "agent_instrument": ("the tool", "the person who uses it"),
    "object_instrument": ("the tool", "the object it handles"),
    "instrument_patient": ("the person or thing it is applied to", "the tool"),
    "dependence": ("what is controlled or depends", "what controls it or it depends on"),
    "representation": ("what stands for the other", "what is represented"),
    "sender_receiver": ("the receiver", "the sender"),
    "sender_object": ("what is sent or transmitted", "the sender or what transmits it"),
    "object_recipient": ("the recipient", "what it receives"),
    "antonym": ("a concept", "its contrary: the two ends of a scale"),
    "contradictory": ("a concept", "its negation: what is not one is the other"),
}
SYMMETRIC = {"spatial", "antonym", "contradictory"}
NONE = "none of these"
INSTRUCTIONS = (
    "The state gives a concept A with its definition, and a concept B that this definition mentions, with the words "
    "of the mention. A and B are associated. According to the definition of A, which of these statements about A and "
    "B is true? Check which of the two plays which role. Answer 'none of these' if no statement is true.")
# property -> subtype; left out: "used as" (a kind as much as a use) and RO_0004025 (retyped in TOM)
OBO = {"RO_0004026": "container_content", "RO_0001025": "container_content", "RO_0002100": "container_content",
       "BFO_0000066": "action_location", "RO_0002220": "spatial"}
TESTED = ("causal", "temporal", "spatial", "container_content", "action_location", "producer_product",
          "material_product", "sender_object")


def options(type_: str) -> dict[str, str]:
    """option -> its description, for the subtypes of one type; the option's name holds the subtype and A's end."""
    out = {}
    for sub, (x, y) in ROLES.items():
        if associative_type(sub) == type_:
            out[f"{sub}: A to B"] = f"A is {x}, and B is {y}."
            if sub not in SYMMETRIC:
                out[f"{sub}: B to A"] = f"B is {x}, and A is {y}."
    return out


def stated(cfg) -> dict[tuple[str, str], set[tuple[str, str]]]:
    """(from key, to key) -> {(subtype, property)}. Edges are upward already (`direction` only says which end states
    them), except "occurs in" in data normalized before 2026-12-14, spatial then: event first, the place is `_from`."""
    out = defaultdict(set)
    for s in ("ols", "agrovoc"):
        for e in live_entries(normalized_runs(cfg, [s])[s]):
            for r in e.relations:
                prop = (r.raw_type or "").split(" ")[0]
                sub = OBO.get(prop, r.type.value)
                if sub in TESTED and prop != "RO_0004025":
                    ends = (e.key, concept_key(s, r.target))
                    turn = sub == "action_location" and r.type.value == "spatial"
                    out[ends[::-1] if turn else ends].add((sub, prop))
    return out


def export(cfg, out_dir: Path, handover: Path, typed: Path) -> None:
    rng, gold, pool, seen = random.Random(13), stated(cfg), defaultdict(list), set()

    def add(a, b, lang, state_a, state_b, mention, source, handed):
        subs = {(sub, end) for end, k in (("A to B", (a, b)), ("B to A", (b, a))) for sub, _ in gold.get(k, ())}
        if len({s for s, _ in subs}) != 1 or (a, b, lang) in seen:
            return
        seen.add((a, b, lang))
        sub = next(iter(subs))[0]
        want = ["spatial: A to B"] if sub == "spatial" else sorted(f"{s}: {end}" for s, end in subs)
        pool[sub].append((not handed, rng.random(), a, b, lang, state_a, state_b, mention, source, want))

    for i in bench.read_items(handover / "items.jsonl.gz").values():
        if i["task"] == "characteristic":
            s = i["request"]["state"]
            add(i["concept"], i["target"], i["lang"], s["A"], s["B"], s["mention"], i["source"], True)
    for i in bench.read_items(typed / "items.jsonl.gz").values():
        s = i["request"]["state"]
        for bid, hs in i["handoffs"].items():
            add(i["concept"], i["candidates"][bid]["key"], i["lang"], s["A"], s["candidates"][bid], hs[0]["label"],
                hs[0]["group"], False)
    out_dir.mkdir(parents=True, exist_ok=True)
    counts, n = Counter(), 0
    with gzip.open(out_dir / "items.jsonl.gz", "wt", encoding="utf-8") as f:
        for sub, rows in sorted(pool.items()):
            counts[f"available:{sub}"] = len(rows)
            for later, _, a, b, lang, sa, sb, mention, source, want in sorted(rows, key=lambda x: x[:2])[:PER_SUBTYPE]:
                crit = list(options(associative_type(sub)).items())
                rng.shuffle(crit)
                f.write(json.dumps({
                    "id": f"subtype:{lang}:{a}:{b}", "task": "subtype", "lang": lang, "concept": a, "target": b,
                    "type": sub, "source": source, "handed_over": not later, "gold": {"subtype": want},
                    "request": {"state": {"language": lang, "A": sa, "B": sb, "mention": mention},
                                "questions": {"subtype": {
                                    "type": "choice", "instructions": INSTRUCTIONS,
                                    "criteria": dict(crit) | {NONE: "No statement above is true of A and B."}}}}},
                    ensure_ascii=False) + "\n")
                counts[f"{sub}:{lang}:{'handed over' if not later else 'stated'}"] += 1
                n += 1
    _finish(out_dir, {"task": "subtypes", "gold": "relations the sources state, with their direction", "seed": 13},
            bench.load_classes(), counts)
    print(n, "requests")
    for k, v in sorted(counts.items()):
        print(f"  {k:44} {v}")


def score(bundle: Path, handover: Path) -> None:
    items, report = bench.read_items(bundle / "items.jsonl.gz"), {}
    first = bench.read_items(handover / "items.jsonl.gz")
    for path in sorted(bundle.glob("results-*.jsonl")):
        m = path.stem.split("-")[1]
        said = {r["id"]: max(p, key=p.get) for r in bench.read_results(path) if r.get("answers")
                for p in [r["answers"]["subtype"]["probabilities"]]}
        step1 = {r["id"]: max(p, key=p.get) for r in bench.read_results(next(handover.glob(f"results-{m}-*")))
                 if r.get("answers") for p in [next(iter(r["answers"].values()))["probabilities"]]}
        rows = defaultdict(list)
        for i in items.values():
            a, want = said.get(i["id"], ""), i["gold"]["subtype"]
            hit = a.split(":")[0] == i["type"]
            rows[i["type"]].append((hit, a in want, a == NONE, i["lang"]))
            k = i["id"].replace("subtype:", "characteristic:")
            if k in first:
                rows["both steps"].append((step1[k] == associative_type(i["type"]),
                                           step1[k] == associative_type(i["type"]) and a in want, False, i["lang"]))
        subs = [s for s in rows if s != "both steps"]
        print(m)
        report[m] = {}
        for s in [*subs, "both steps"]:
            v = rows[s]
            right, oriented, none = (sum(x[k] for x in v) / len(v) for k in range(3))
            report[m][s] = {"n": len(v), "subtype": right, "with direction": oriented, "none": none}
            print(f"  {s:20}{len(v):5}  {'type' if s == 'both steps' else 'subtype'} {right:6.1%}  "
                  f"and direction {oriented:6.1%}  none {none:6.1%}")
        mean = {k: sum(report[m][s][k] for s in subs) / len(subs) for k in ("subtype", "with direction")}
        report[m]["mean"] = mean
        print(f"  {'mean of subtypes':20}       subtype {mean['subtype']:6.1%}  and direction "
              f"{mean['with direction']:6.1%}")
        print("  ", Counter((i["type"], said.get(i["id"])) for i in items.values()
                            if said.get(i["id"]) not in i["gold"]["subtype"]).most_common(8))
    (bundle / "score.json").write_text(json.dumps(report, indent=1))


if __name__ == "__main__":
    paths = [Path(p) for p in sys.argv[2:]]
    export(load_config(), *paths) if sys.argv[1] == "export" else score(*paths)
