"""The benchmark of TOM's questions in two steps (tom/llm/decide.py), on cases whose answer a source states:

genus        the definitions of handover_benchmark.py where no genus was found, with the same options: the new wording
             (the concept and its definition in the question) and the same one with them in the state (genus_state)
direction    part-whole pairs: which of the two is the part (handover_benchmark.py, then part_benchmark.py)
subtype      the oppositions of opposition_gold.py
characteristic  every untyped characteristic of the genus definitions: their "kind" answers become genus options
options      (second bundle) the genus again, with the options TOM really finds, the "kind" answers first

From the TOM repository, B a bundle directory, H and P the bundles of handover_benchmark.py and part_benchmark.py:
    python questions_benchmark.py export B H P
    python questions_benchmark.py options B H MODEL     (after B is answered; writes B-options-MODEL)
    python questions_benchmark.py score B H
"""
import gzip
import json
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

from opposition_gold import pairs

from tom.config import load_config
from tom.llm import bench
from tom.llm.decide import NONE, answers, export_questions, questions, request, subtype_request
from tom.llm.decide import _Source as Source
from tom.llm.tasks import _finish
from tom.model import concept_key
from tom.relations.extract import live_entries, normalized_runs

GENUS_STATE = (
    "The state gives a concept and its definition. Which of the following concepts is its genus proximum? The genus "
    "proximum is the closest broader concept: the defined concept is a kind of it, and no other concept comes between "
    "the two. Answer 'none of these' if no option is the genus proximum.")
MODELS = ("pplx", "d3", "onejev", "nimble")


def genera(handover: Path) -> list[dict]:
    return [i for i in bench.read_items(handover / "items.jsonl.gz").values()
            if i["task"] == "genus2" and i["reason"] != "ordinary"]


def write(out: Path, items: list[dict], params: dict) -> None:
    out.mkdir(parents=True, exist_ok=True)
    with gzip.open(out / "items.jsonl.gz", "wt", encoding="utf-8") as f:
        for i in items:
            f.write(json.dumps(i, ensure_ascii=False) + "\n")
    counts = Counter(f"items:{i['task']}:{i['lang']}" for i in items)
    _finish(out, params | {"questions_version": questions()["version"], "seed": 13}, bench.load_classes(), counts)
    print(len(items), "requests", dict(sorted(counts.items())))


def wholes(cfg) -> set[tuple[str, str]]:
    """(part, whole) that a source states; `direction` only says which end states it, the ends are part and whole."""
    out = set()
    for s in ("ols", "agrovoc", "iate", "termdat"):
        for e in live_entries(normalized_runs(cfg, [s])[s]):
            for r in e.relations:
                if r.type.value == "partitive" and r.target_source in (None, s):
                    out.add((e.key, concept_key(s, r.target)))
    return out


def export(cfg, out: Path, handover: Path, parts: Path) -> None:
    rng, items, seen = random.Random(13), [], set()
    genus = genera(handover)
    for i in genus:
        st, q = i["request"]["state"], i["request"]["questions"]["genus"]
        base = {k: i[k] for k in ("lang", "concept", "source", "reason", "gold")}
        new = request("genus", {"language": i["lang"]}, q["criteria"], term=st["term"], definition=st["definition"])
        state = {"state": st, "questions": {"genus": q | {"instructions": GENUS_STATE}}}
        items += [base | {"id": f"{t}:{i['lang']}:{i['concept']}", "task": t, "request": r}
                  for t, r in (("genus", new), ("genus_state", state))]
    stated = wholes(cfg)

    def part(a, b, lang, state, source, handed) -> None:
        ends = [(a, b) in stated, (b, a) in stated]
        if sum(ends) == 1 and (a, b, lang) not in seen:
            seen.add((a, b, lang))
            items.append({"id": f"direction:{lang}:{a}:{b}", "task": "direction", "lang": lang, "concept": a,
                          "target": b, "source": source, "handed_over": handed,
                          "gold": {"direction": ["A is a part of B" if ends[0] else "B is a part of A"]},
                          "request": request("direction", state, questions()["direction"]["options"])})

    for i in bench.read_items(handover / "items.jsonl.gz").values():
        if i["task"] == "characteristic" and i["type"] == "partitive":
            part(i["concept"], i["target"], i["lang"], i["request"]["state"], i["source"], True)
    for i in bench.read_items(parts / "items.jsonl.gz").values():
        s = i["request"]["state"]
        for bid, hs in i["handoffs"].items():
            part(i["concept"], i["candidates"][bid]["key"], i["lang"], {
                "language": i["lang"], "A": s["A"], "B": s["candidates"][bid], "mention": hs[0]["label"]},
                hs[0]["group"], False)
    opposed = {w: [x for x in pairs(cfg) if x["subtype"] == w] for w in ("contradictory", "antonym")}
    for x in opposed["contradictory"] + rng.sample(opposed["antonym"], 100):
        state = {"language": x["lang"], "A": x["A"], "B": x["B"], "mention": x["mention"]}
        items.append({"id": f"subtype:{x['lang']}:{x['a']}:{x['b']}", "task": "subtype", "lang": x["lang"],
                      "concept": x["a"], "target": x["b"], "source": x["source"], "type": x["subtype"],
                      "named": x["named"], "gold": {"subtype": [f"{x['subtype']}: A to B"]},
                      "request": subtype_request(state, "opposition", rng)})
    for s in sorted({i["source"] for i in genus}):
        tmp = out.with_name(f"{out.name}-{s}")
        export_questions(cfg, tmp, s, only={(i["concept"], i["lang"]) for i in genus if i["source"] == s})
        items += bench.read_items(tmp / "items.jsonl.gz").values()
        for f in tmp.iterdir():
            f.unlink()
        tmp.rmdir()
    write(out, items, {"task": "questions benchmark", "gold": "parents and relations the sources state"})


def options(cfg, bundle: Path, handover: Path, model: str) -> None:
    """The genus with the options TOM finds itself; the right answer is the stated parent, or none when TOM's options
    don't hold it."""
    kinds, items, rng, n = defaultdict(list), [], random.Random(13), Counter()
    for i, choice, conf, _ in answers(bundle, model):
        if i["task"] == "characteristic" and choice == "kind":
            kinds[i["concept"], i["lang"]].append((-conf, i["target"]))
    by_source = defaultdict(list)
    for i in genera(handover):
        by_source[i["source"]].append(i)
    for s, its in by_source.items():
        src = Source(cfg, s)
        for i in its:
            k, lang = i["concept"], i["lang"]
            c, said = src.concepts[k], [b for _, b in sorted(kinds.get((k, lang), ()))]
            parents = set(c.parents)
            for name, ks in (("terms", []), ("with kinds", said)):
                n[name] += any(parents & set(v) for v, _ in src.genus_options(k, lang, ks).values())
            n["kind answers"] += bool(said)
            n["a kind is the parent"] += bool(parents & set(said))
            opts = src.genus_options(k, lang, said)
            n["no option"] += not opts
            if not opts:
                continue
            order = rng.sample(sorted(opts), len(opts))
            right = [x for x in order if parents & set(opts[x][0])]
            items.append({"id": f"genus:{lang}:{k}", "task": "genus", "lang": lang, "concept": k, "source": s,
                          "reason": i["reason"], "gold": {"genus": right or [NONE]},
                          "request": request("genus", {"language": lang}, {x: opts[x][1] for x in order} | {NONE: None},
                                             term=c.labels[lang], definition=c.definitions[lang])})
    print("definitions", sum(map(len, by_source.values())), dict(n))
    write(bundle.with_name(f"{bundle.name}-options-{model}"), items,
          {"task": "genus options", "kinds_from": f"{bundle.name}:{model}", "found": dict(n)})


def score(bundle: Path, handover: Path) -> None:
    old = {i["concept"] + i["lang"]: i for i in genera(handover)}
    for m in MODELS:
        rows = defaultdict(list)
        for i, choice, _, _ in answers(bundle, m):
            if "gold" not in i:
                rows["characteristic said", choice].append(1)
                continue
            ok, t = choice in next(iter(i["gold"].values())), i["task"]
            rows[t, "all"].append(ok)
            rows[t, i["lang"]].append(ok)
            if "reason" in i:
                rows[t, i["reason"]].append(ok)
            if t == "direction":
                rows[t, "handed over" if i["handed_over"] else "stated"].append(ok)
            if t == "subtype":
                rows[t, i["type"] + (" named" if i["named"] else " not named")].append(ok)
        for i, choice, _, _ in answers(handover, m):
            if i["task"] == "genus2" and i["concept"] + i["lang"] in old:
                rows["genus, wording before", "all"].append(choice in next(iter(i["gold"].values())))
        print(m)
        for (t, g), v in sorted(rows.items()):
            print(f"  {t + ': ' + g:40}{len(v):6}" + ("" if t.endswith("said") else f"{sum(v) / len(v):8.1%}"))


if __name__ == "__main__":
    what, *args = sys.argv[1:]
    if what == "export":
        export(load_config(), *map(Path, args))
    elif what == "options":
        options(load_config(), Path(args[0]), Path(args[1]), args[2])
    else:
        score(*map(Path, args))
