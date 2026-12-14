"""Gold for the subtype of an opposition (ISO 704:2022 Table 1), which no source states: the antonym pairs of IATE,
TERMDAT and FranceTerme, when the two terms themselves show the subtype. A's definition names B (`named`), except in
most contraries: a definition that names the contrary nearly always negates it.

contradictory  one term is the other with a negation (measurable / non-measurable heat, organic / inorganic)
antonym        the terms differ by one word, a contrary of the list below (active / passive), and A's definition states
               no negation ("other than", "not"...), which would make B the negation of A

Every other pair is left out. From the TOM repository: python opposition_gold.py  (prints the pairs, to be read)
"""
import re
from collections import defaultdict

from tom.config import load_config
from tom.llm import bench
from tom.model import concept_key
from tom.relations.extract import live_entries, normalized_runs
from tom.relations.rules import canon

NEG = {"en": r"non|un|in|im|il|ir|a|an|not", "fr": r"non|in|im|il|ir|a|an"}
CONTRARY = {
    "en": "active passive|long short|high low|higher lower|upper lower|major minor|maximum minimum|positive negative|"
          "increase decrease|large small|hard soft|strong weak|heavy light|internal external|voluntary mandatory|"
          "compulsory voluntary|voluntary compulsory|fast slow|deep shallow|hot cold|warm cold|wet dry|thick thin|"
          "upstream downstream|ascending descending|vertical horizontal|inner outer|public private|open closed|"
          "rising falling|early late|old new|natural artificial|simple complex|fixed variable|export import|up down",
    "fr": "actif passif|active passive|long court|longue courte|haut bas|haute basse|supérieur inférieur|"
          "supérieure inférieure|majeur mineur|majeurs mineurs|maximum minimum|maximal minimal|positif négatif|"
          "positive négative|fort faible|forte faible|lourd léger|interne externe|intérieur extérieur|"
          "volontaire obligatoire|facultatif obligatoire|rapide lent|chaud froid|sec humide|amont aval|"
          "ascendant descendant|vertical horizontal|public privé|publique privée|ouvert fermé|ouverte fermée|"
          "naturel artificiel|naturelle artificielle|simple complexe|fixe variable|ancien nouveau|grand petit"}
PAIRS = {lang: {frozenset(map(canon, p.split())) for p in v.split("|")} for lang, v in CONTRARY.items()}
NEGATES = {"en": r"\b(not|no|other than|without|non|neither|never|cannot|un\w+|except|nor)\b",
           "fr": r"\b(ne|n|non|pas|sans|autres? que|aucune?|ni|sauf|excepté)\b"}


def subtype(a: str, b: str, definition: str, lang: str) -> str | None:
    a, b, short = canon(a), canon(b), canon(definition)
    for x, y in ((a, b), (b, a)):
        xs, ys = x.split(), y.split()
        if " ".join(w for w in xs if w not in ("non", "not")) == y and xs != ys:
            return "contradictory"
        if len(xs) == len(ys) and len(diff := [(v, w) for v, w in zip(xs, ys, strict=True) if v != w]) == 1:
            v, w = diff[0]
            if len(w) > 3 and re.fullmatch(f"({NEG[lang]})-?{re.escape(w)}", v):
                return "contradictory"
            if frozenset(diff[0]) in PAIRS[lang] and not re.search(NEGATES[lang], short):
                return "antonym"
    return None


def pairs(cfg) -> list[dict]:
    out = []
    for s in ("iate", "termdat", "franceterme"):
        concepts, opposed = bench._load(cfg, s, None), defaultdict(set)
        for e in live_entries(normalized_runs(cfg, [s])[s]):
            for r in e.relations:
                if r.type.value in ("antonym", "contradictory"):
                    t = concept_key(s, r.target)
                    opposed[e.key].add(t)
                    opposed[t].add(e.key)
        for a, bs in sorted(opposed.items()):
            for b in sorted(bs):
                ca, cb = concepts.get(a), concepts.get(b)
                for lang in ("en", "fr"):
                    if not ca or not cb or lang not in ca.labels or lang not in ca.definitions or lang not in cb.labels:
                        continue
                    named = f" {canon(cb.labels[lang])} " in f" {canon(ca.definitions[lang])} "
                    sub = subtype(ca.labels[lang], cb.labels[lang], ca.definitions[lang], lang)
                    if sub == "antonym" or (sub and named):
                        out.append({"a": a, "b": b, "lang": lang, "source": s, "subtype": sub, "named": named,
                                    "A": {"term": ca.labels[lang], "definition": ca.definitions[lang]},
                                    "B": {"term": cb.labels[lang], "definition": cb.definitions.get(lang)},
                                    "mention": cb.labels[lang]})
    return out


if __name__ == "__main__":
    found = pairs(load_config())
    for x in sorted(found, key=lambda x: (x["subtype"], x["lang"])):
        print(x["subtype"][:6], x["lang"], "|", x["A"]["term"], "|", x["B"]["term"], "|", x["A"]["definition"][:170])
    print(len(found), {k: sum((x["subtype"], x["lang"]) == k for x in found)
                       for k in {(x["subtype"], x["lang"]) for x in found}})
