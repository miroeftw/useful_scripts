"""A benchmark of the two decisions TOM hands over to a language model, on real cases whose answer a source states:

genus           definitions where neither the rules nor the parsing found a genus, sampled by the reason the rules gave
                up (L-* codes), and as many ordinary definitions; right answer: the source's own parent. Asked with the
                October instructions (genus) and with ones written for these definitions (genus2).
characteristic  untyped characteristics (S-A2) linking two concepts that the source itself relates; one question: a
                kind, a part, one of ISO 704's eight associative types, or none.

From the TOM repository: python handover_benchmark.py export|score data/llm/bench-handover-YYYYMMDD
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
from tom.relations.extract import latest_relations, live_entries, normalized_runs

SOURCES = ["agrovoc", "eurovoc", "gemet", "iate", "termdat", "ols"]
LANGS = ("en", "fr")
REASONS = {"L-NOMATCH": "not delimited", "L-CIRC": "circular", "L-ADJ": "adjective", "L-PRONOUN": "pronoun",
           "L-INCOMPLETE": "incomplete", "L-EXAMPLES": "examples", "L-META": "about the word"}
PER_REASON, PER_GROUP, GROUP_CAP_OLS = 150, 60, 10  # items per reason and language; per source and language; per OLS ontology
PER_TYPE, PER_SET, SET_CAP_OLS = 200, 80, 15  # characteristics per relation and language; per source and language; per ontology

GENUS2 = (
    "The state gives a term and its definition. Which of the options is the closest broader concept of the defined "
    "term, the concept of which it is a kind, one level up? The definition may not name it plainly: it may repeat the "
    "term, open with an adjective, a pronoun or examples, describe the word rather than the thing, or be cut short. "
    "Judge from the whole definition, the term itself and the definitions of the options. A concept further up (the "
    "broader concept of the broader concept) is not the answer, nor is another concept of the same level. Answer "
    "'none of these' if no option is the closest broader concept.")

CHARACTERISTIC = (
    "The state gives a concept A with its definition, and a concept B that this definition mentions, with the words "
    "of the mention. According to the definition of A, how are A and B related? Judge the relation between the two "
    "concepts, in either direction. Answer 'none' if the definition mentions B without any of these relations.")
OPTIONS = {
    "kind": "One is a kind of the other: every A is a B, or every B is an A.",
    "part": "One is a part, a component or a member of the other, and not a kind of it. Example: keel and sailing boat.",
    "contiguity": "The objects are close together or belong together: something and the place or container it is in, an "
                  "accessory and its device, a material and its state, an object and its owner. Example: kettle and "
                  "limescale.",
    "sequential": "One comes before the other or brings it about: cause and effect, earlier and later events, stages "
                  "of one development, objects placed in an order. Example: drought and crop failure.",
    "activity": "An action and something that takes part in it: who does it, what it acts on, its tool, method, place "
                "or purpose. Example: auditing and auditor.",
    "origin": "A product and where it comes from: its maker, its raw material or source, the tool that makes it. "
              "Example: cheese and milk.",
    "instrumental": "A tool and its user, or a tool and what it is applied to. Example: stethoscope and physician.",
    "interactional": "One controls the other, depends on it or stands for it. Example: thermostat and heating system.",
    "transmission": "A sender, a receiver or what passes between them. Example: lighthouse and ship.",
    "opposition": "The concepts are opposites, or one is the negation of the other. Example: soluble and insoluble.",
    "none": "The definition gives none of these relations between A and B."}
# what counts as right, fixed before any answer was read (ISO 704:2022 Table 1); left out: "used as" pairs (a kind as
# much as a use) and RO_0004025 (a disease's dysfunction, retyped in TOM)
EXPECTED = {"partitive": ["part"], "causal": ["sequential"], "temporal": ["sequential"],
            "material_product": ["origin"], "producer_product": ["origin"], "antonym": ["opposition"],
            "generic": ["kind"], "RO_0004026": ["contiguity"], "RO_0001025": ["contiguity"],
            "RO_0002100": ["contiguity"], "RO_0002220": ["contiguity", "sequential"], "BFO_0000066": ["activity"]}


def _expected(type_: str, raw: str) -> list[str] | None:
    prop = raw.split(" ")[0]
    return None if prop == "RO_0004025" else EXPECTED.get(prop) or EXPECTED.get(type_)


def _capped(pools: dict[str, list], total: int, rng: random.Random, cap) -> list:
    """`total` per language drawn from the pools, at most cap(group) from each, every group getting its share first."""
    out = []
    for lang in LANGS:
        drawn = []
        for g in sorted(g for g in pools if g.endswith(f":{lang}")):
            pool = sorted(pools[g], key=str)
            rng.shuffle(pool)
            drawn += list(enumerate(pool[:cap(g)]))
        drawn.sort(key=lambda x: x[0])
        out += [x for _, x in drawn[:total]]
    return out


def export(cfg, out_dir: Path) -> None:
    rng, counts, runs, items = random.Random(13), Counter(), {}, []
    genus_pool = defaultdict(lambda: defaultdict(list))  # reason -> group -> (source, concept, lang)
    char_pool = defaultdict(lambda: defaultdict(list))  # type -> group -> pair
    loaded = {}
    for s in SOURCES:
        dirs = {"rules": latest_relations(cfg, source=s), "semantic": latest_relations(cfg, "semantic", source=s)}
        runs[s] = {k: d.name for k, d in dirs.items()}
        concepts = bench._load(cfg, s, None)
        scope, stated = {}, defaultdict(set)
        for e in live_entries(normalized_runs(cfg, [s])[s]):
            scope[e.key] = e.scope if s == "ols" else s
            for r in e.relations:
                if r.target_source in (None, s):
                    stated[frozenset((e.key, bench.concept_key(s, r.target)))].add((r.type.value, r.raw_type or ""))
        children, labels = defaultdict(list), defaultdict(dict)
        for c in concepts.values():
            for p in c.parents:
                children[p].append(c.key)
            for lang in LANGS:
                if lang in c.labels:
                    labels[scope[c.key], lang].setdefault(bench.canon(c.labels[lang]), c.key)
        loaded[s] = (bench._Context(concepts, children, {}, bench.load_classes(), rng), labels, scope)
        has = set()
        for d in dirs.values():
            for line in open(d / "edges.jsonl"):
                e = json.loads(line)
                if e["type"] in ("generic", "instance"):
                    has.add((e["_from"].split("/")[1], e["definition_lang"]))

        def usable(k: str, lang: str, concepts=concepts) -> bool:
            c = concepts.get(k)
            return bool(c and lang in c.labels and lang in c.definitions
                        and any(lang in concepts[p].labels for p in c.parents))

        failed = set()
        for line in open(dirs["rules"] / "handoff.jsonl"):
            h = json.loads(line)
            k = (h["concept"], h["lang"])
            failed.add(k)
            if h["lang"] in LANGS and k not in has and usable(*k):
                codes = [c for c in h["codes"] if c in REASONS]
                codes = ["L-INCOMPLETE"] if "L-INCOMPLETE" in codes else codes
                if len(codes) == 1:
                    genus_pool[REASONS[codes[0]]][f"{scope[k[0]]}:{k[1]}"].append((s, *k))
        for k in sorted(has - failed):
            if k[1] in LANGS and usable(*k):
                genus_pool["ordinary"][f"{scope[k[0]]}:{k[1]}"].append((s, *k))
        seen = set()
        for line in open(dirs["semantic"] / "handoff.jsonl"):
            h = json.loads(line)
            if len(h["targets"]) != 1 or "ambiguous" in h["codes"] or h["lang"] not in LANGS:
                continue
            a, b, lang = h["concept"], h["targets"][0].split("/")[-1], h["lang"]
            st = stated.get(frozenset((a, b)), set())
            if len({t for t, _ in st}) != 1 or (a, b, lang) in seen or b not in concepts or lang not in \
                    concepts[b].labels or a not in concepts or lang not in concepts[a].definitions \
                    or lang not in concepts[a].labels:
                continue
            type_, raw = sorted(st)[0]
            if want := _expected(type_, raw):
                seen.add((a, b, lang))
                name = {"producer_product": "material_product", "temporal": "causal"}.get(type_, type_)
                char_pool[name][f"{scope[a]}:{lang}"].append(
                    (s, a, b, lang, f"{h['trigger']} {h['filler']}".strip(), raw, want))

    def cap(ols: int, other: int):
        return lambda g: other if g.split(":")[0] in SOURCES else ols

    available = {"genus": {r: {g: len(v) for g, v in gs.items()} for r, gs in genus_pool.items()},
                 "characteristic": {r: {g: len(v) for g, v in gs.items()} for r, gs in char_pool.items()}}
    for reason, gs in sorted(genus_pool.items()):
        for s, k, lang in _capped(gs, PER_REASON, rng, cap(GROUP_CAP_OLS, PER_GROUP)):
            ctx, labels, scope = loaded[s]
            c = ctx.concepts[k]
            own = c.labels[lang].lower()  # a parent of the same name can't be an option
            gold = {p for p in c.parents if ctx.concepts[p].labels.get(lang, own).lower() != own}
            item = gold and bench._genus_item(c, lang, gold, ctx, labels[scope[k], lang], 7,
                                              leave_out_gold=rng.random() < 0.15)
            if not item:
                continue
            q = item["request"]["questions"]["genus"]
            meta = {"reason": reason, "source": s, "scope": scope[k]}
            items.append(item | meta)
            items.append(item | meta | {"id": item["id"].replace("genus:", "genus2:"), "task": "genus2", "request": {
                "state": item["request"]["state"], "questions": {"genus": q | {"instructions": GENUS2}}}})
            counts[f"genus:{lang}:{reason}"] += 1
    for type_, gs in sorted(char_pool.items()):
        for s, a, b, lang, words, raw, want in _capped(gs, PER_TYPE, rng, cap(SET_CAP_OLS, PER_SET)):
            ctx, _, scope = loaded[s]
            ca, cb = ctx.concepts[a], ctx.concepts[b]
            items.append({
                "id": f"characteristic:{lang}:{a}:{b}", "task": "characteristic", "lang": lang, "concept": a,
                "target": b, "type": type_, "property": raw, "source": s, "scope": scope[a],
                "gold": {"characteristic": want},
                "request": {"state": {"language": lang,
                                      "A": {"term": ca.labels[lang], "definition": ca.definitions[lang]},
                                      "B": {"term": cb.labels[lang], "definition": cb.definitions.get(lang)},
                                      "mention": words},
                            "questions": {"characteristic": {"type": "choice", "instructions": CHARACTERISTIC,
                                                             "criteria": OPTIONS}}}})
            counts[f"characteristic:{lang}:{type_}"] += 1
    out_dir.mkdir(parents=True, exist_ok=True)
    with gzip.open(out_dir / "items.jsonl.gz", "wt", encoding="utf-8") as f:
        for i in items:
            f.write(json.dumps(i, ensure_ascii=False) + "\n")
    _finish(out_dir, {"task": "hand-overs", "gold": "parents and relations the sources state", "seed": 13,
                      "available": available, "runs": runs}, bench.load_classes(), counts)
    print(len(items), "requests")
    for k, v in sorted(counts.items()):
        print(f"  {k:40} {v}")


def score(bundle: Path) -> None:
    items = bench.read_items(bundle / "items.jsonl.gz")
    said, report = {}, {}
    for path in sorted(bundle.glob("results-*.jsonl")):
        m = path.stem.split("-")[1]
        said[m] = {r["id"]: max(p, key=p.get) for r in bench.read_results(path) if r.get("answers")
                   for p in [next(iter(r["answers"].values()))["probabilities"]]}
    groups = defaultdict(list)
    for i in items.values():
        sub = i.get("reason") or i["type"]
        for g in ((i["task"], "all"), (i["task"], sub), (i["task"], i["lang"])) + (
                ((i["task"], "handed over"),) if i.get("reason", "ordinary") != "ordinary" else ()):
            groups[g].append(i)
    print(f"{'':34}{'n':>5}" + "".join(f"{m:>9}" for m in said))
    for g, its in sorted(groups.items()):
        row = {m: sum(a.get(i["id"]) in next(iter(i["gold"].values())) for i in its) / len(its)
               for m, a in said.items()}
        report[":".join(g)] = {"n": len(its), **row}
        print(f"{g[0] + ': ' + g[1]:34}{len(its):5}" + "".join(f"{100 * v:9.1f}" for v in row.values()))
    for m, a in said.items():
        conf = defaultdict(Counter)
        for i in items.values():
            if i["task"] == "characteristic":
                conf[i["type"]][a.get(i["id"])] += 1
        print(m, {t: c.most_common(4) for t, c in conf.items()})
    (bundle / "score.json").write_text(json.dumps(report, indent=1))


if __name__ == "__main__":
    export(load_config(), Path(sys.argv[2])) if sys.argv[1] == "export" else score(Path(sys.argv[2]))
