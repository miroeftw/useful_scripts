"""What each extraction stage adds on TOM's LLM benchmark items (paper, Figure fig:stages): precision, recall and F1 of
the rules alone, the rules with the syntactic analysis, and then the language model, per question (genus, relation),
gold standard and language. Same items and gold as Table tab:llm-accuracy.

- rules: the bundle's rules answers, recomputed from the rules run it was rescored on (manifest `rules_rescored`);
- + syntactic (semantic run): the same, from the rules' edges plus the source's newest semantic run (typed edges S-A1 and the parse's
  genus S-G; plain associations S-A2 are left out: they wait for the LLM stage);
- + LLM: relation: OneJev's answer where its calibrated confidence reaches the frozen threshold
  (configs/llm_gate.yaml), else the previous answer (OneJev passed the gate everywhere); genus: pplx-decider-flash's
  answer on every question, as the suggestions terminologists see (it passed nowhere, so no genus edge comes from it).
- generic: the relation questions whose gold is hierarchical (DOID's is_a both ways; the thesauri's broader, where kind,
  part or instance are accepted). Every pair has a relation to find, so "none" counts as no answer, as in
  `tom llm score-t2` (the other categories of Figure fig:stages). `all` merges the pairs of every source and language.
Precision over the questions answered, recall over all questions, F1 their harmonic mean; all items (the threshold
was set on half of them).

Usage, from the TOM root: ./venv/bin/python ../useful_scripts/mdtt2027_tom/stage_f1.py [--out f.json]
"""
from __future__ import annotations

import gzip
import json
import sys
from collections import defaultdict
from pathlib import Path

import yaml

from tom.config import load_config
from tom.llm.bench import NONE, _Context, _gold_list, _merged, _rule_edges, _temper, read_results

BUNDLES = {"bench-doid-20261023": ("ols", ["en"]), "bench-agrovoc-20261023": ("agrovoc", ["en", "fr"]),
           "bench-eurovoc-20261029": ("eurovoc", ["en", "fr"])}
MODELS = {"genus": "results-pplx-flash-t4.jsonl", "relation": "results-onejev-OneJev1.6-9B.jsonl"}

NONE_REL = "none"  # the relation question's "no relation" answer


class Everything:
    def __contains__(self, _) -> bool:
        return True


def semantic_run(rel: Path, source: str) -> Path:
    runs = []
    for d in sorted(rel.glob("semantic-*")):
        s = d / "summary.json"
        if s.exists() and json.loads(s.read_text())["params"].get("sources") == [source] and \
                not json.loads(s.read_text())["params"].get("scope"):
            runs.append(d)
    return runs[-1]


def semantic_edges(run: Path) -> dict[tuple[str, str], list[tuple]]:
    found = defaultdict(list)
    with open(run / "edges.jsonl") as f:
        for line in f:
            if ":S-A2" in line:
                continue
            e = json.loads(line)
            found[(e["_from"].split("/", 1)[1], e["definition_lang"])].append(
                (-(e.get("confidence") or 0), e["type"], e["_to"].split("/", 1)[1]))
    return {k: [(t, to) for _, t, to in sorted(v)] for k, v in found.items()}


def answers(item: dict, ctx: _Context) -> dict:
    lang, a = item["lang"], item["concept"]
    if item["task"] == "genus":
        options = {lb: o["key"] for lb, o in item["options"].items()}
        answer = item["gold"]["genus"][0]
        by_key = {k: lb for lb, k in options.items()}
        if answer != NONE:
            by_key |= {g: by_key[options[answer]] for g in item["gold_keys"]}
        if (a, lang) not in ctx.rules:
            return {"genus": None}
        return {"genus": next((by_key[t] for t, kind in [(t, r) for r, t in ctx.rules[(a, lang)]]
                               if kind == "generic" and t in by_key), NONE)}
    return {f"relation__{bid}": ctx.rule_answer(a, meta["key"], lang)[0] for bid, meta in item["candidates"].items()}


def prf(rows: list[tuple[bool, bool]]) -> dict:
    n, answered, right = len(rows), sum(a for a, _ in rows), sum(ok for a, ok in rows if a)
    p, r = (right / answered if answered else 0.0), right / n
    return {"n": n, "answered": answered, "precision": round(p, 4), "recall": round(r, 4),
            "f1": round(2 * p * r / (p + r), 4) if p + r else 0.0}


def main() -> None:
    cfg = load_config()
    rel = cfg.data_dir_path / "relations"
    gate = yaml.safe_load(open("configs/llm_gate.yaml"))["relation"]["languages"]
    out, merged_generic = {}, defaultdict(list)
    for name, (source, langs) in BUNDLES.items():
        b = cfg.data_dir_path / "llm" / name
        manifest = json.loads((b / "manifest.json").read_text())
        rules_run = rel / manifest["rules_rescored"]["rules_run"]
        sem_run = semantic_run(rel, source)
        rules = _rule_edges(rules_run, source, Everything())
        both = defaultdict(list, {k: list(v) for k, v in rules.items()})
        for k, v in semantic_edges(sem_run).items():
            both[k] += v
        ctx_r, ctx_s = object.__new__(_Context), object.__new__(_Context)
        ctx_r.rules, ctx_s.rules = rules, dict(both)
        items = [json.loads(line) for line in gzip.open(b / "items.jsonl.gz", "rt", encoding="utf-8")]
        model = {task: {r["id"]: r for r in read_results(b / f)} for task, f in MODELS.items()}
        rows = defaultdict(lambda: defaultdict(list))  # (task, lang) -> stage -> (answered, right)
        for it in items:
            if it["lang"] not in langs:
                continue
            ra, sa = answers(it, ctx_r), answers(it, ctx_s)
            m = model[it["task"]].get(it["id"])
            for qid, gold in it["gold"].items():
                if not qid.startswith(it["task"]):
                    continue
                g = _gold_list(gold)
                key = (it["task"], it["lang"])
                rows[key]["rules"].append((ra[qid] is not None, ra[qid] in g))
                rows[key]["semantic"].append((sa[qid] is not None, sa[qid] in g))
                final, said_none = (sa[qid] is not None, sa[qid] in g), sa[qid] == NONE_REL
                merged = _merged(((m or {}).get("answers") or {}).get(qid), g)
                if merged is not None:
                    dist, right_key = merged
                    if it["task"] == "relation":
                        dist = _temper(dist, gate[it["lang"]]["temperature"])
                        choice = max(dist, key=dist.get)
                        if dist[choice] >= gate[it["lang"]]["threshold"]:
                            final, said_none = (True, choice == right_key), choice == NONE_REL
                    else:
                        choice = max(dist, key=dist.get)
                        final = (True, choice == right_key)
                rows[key]["llm"].append(final)
                if it["task"] == "relation" and {"A_kind_of_B", "B_kind_of_A"} & set(g):
                    none = {"rules": ra[qid] == NONE_REL, "semantic": sa[qid] == NONE_REL, "llm": said_none}
                    for stage, silent in none.items():
                        row = (False, False) if silent else rows[key][stage][-1]
                        rows[("generic", it["lang"])][stage].append(row)
                        merged_generic[stage].append(row)
        for (task, lang), by_stage in rows.items():
            out.setdefault(task, {})[f"{name.split('-')[1]}:{lang}"] = {
                "rules_run": rules_run.name, "semantic_run": sem_run.name,
                **{s: prf(v) for s, v in by_stage.items()}}
    out["generic"]["all"] = {s: prf(v) for s, v in merged_generic.items()}
    text = json.dumps(out, indent=1)
    if "--out" in sys.argv:
        Path(sys.argv[sys.argv.index("--out") + 1]).write_text(text)
    for task, by in out.items():
        print(task)
        for k, v in by.items():
            print(f"  {k:12} " + "  ".join(f"{s}: P {v[s]['precision']:.2f} R {v[s]['recall']:.2f} F1 {v[s]['f1']:.2f}"
                                           f" ({v[s]['answered']}/{v[s]['n']})" for s in ("rules", "semantic", "llm")))


if __name__ == "__main__":
    main()
