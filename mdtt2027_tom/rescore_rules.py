"""Recompute the rules' answers stored in TOM's LLM benchmark bundles from a newer rules run, so that the model scores
(run once, on GPUs) are compared with the rules the paper describes. The items and their gold come from the source
data, which did not change; only each item's `rules` field is rewritten, as `tom llm export` would have written it
(tom/llm/bench.py: `_genus_item`, `_Context.rule_answer`). The bundle's October answers are kept in
items.rules-<old version>.jsonl.gz, and manifest.json records the run used (`rules_rescored`).

Usage, from the TOM root: ./venv/bin/python rescore_rules.py data/llm/bench-<name>... [--rules-run data/relations/rules-X]
(default: the newest rules run of each bundle's source). Then: tom llm score BUNDLE; tom llm compare BUNDLES.
"""
from __future__ import annotations

import gzip
import json
import shutil
import sys
from datetime import UTC, datetime
from pathlib import Path

from tom.config import load_config
from tom.llm.bench import NONE, _Context, _rule_edges
from tom.relations.extract import latest_relations


class Everything:
    def __contains__(self, _) -> bool:
        return True


def rules_version(run: Path) -> str:
    with open(run / "edges.jsonl") as f:
        e = json.loads(f.readline())
    return e.get("rules_version") or e["provenance"]["rules_version"]  # since 2026-11: in the provenance


def rules_answers(item: dict, ctx: _Context) -> dict:
    lang, a = item["lang"], item["concept"]
    if item["task"] == "genus":
        options = {lb: o["key"] for lb, o in item["options"].items()}
        answer = item["gold"]["genus"][0]
        by_key = {k: lb for lb, k in options.items()}
        if answer != NONE:  # another of the concept's parents is as right as the one shown
            by_key |= {g: by_key[options[answer]] for g in item["gold_keys"]}
        if (a, lang) not in ctx.rules:
            return {"genus": None}
        predicted = [t for r, t in ctx.rules[(a, lang)] if r == "generic"]
        return {"genus": next((by_key[t] for t in predicted if t in by_key), NONE)}
    out = {}
    for bid, meta in item["candidates"].items():
        out[f"relation__{bid}"], out[f"associative_type__{bid}"] = ctx.rule_answer(a, meta["key"], lang)
    return out


def main() -> None:
    args = sys.argv[1:]
    run_arg = Path(args[args.index("--rules-run") + 1]) if "--rules-run" in args else None
    bundles = [Path(a) for a in args if a.startswith("data/") and Path(a) != run_arg]
    cfg = load_config()
    for b in bundles:
        manifest = json.loads((b / "manifest.json").read_text())
        source = manifest["source"]
        run = run_arg or latest_relations(cfg, source=source)
        items = [json.loads(line) for line in gzip.open(b / "items.jsonl.gz", "rt", encoding="utf-8")]
        ctx = object.__new__(_Context)  # rule_answer only reads the rules' edges
        ctx.rules = _rule_edges(run, source, Everything())  # every concept's: the generic chain runs through others
        old = manifest.get("rules_rescored", {}).get("rules_version") or manifest["rules_version"]
        keep = b / f"items.rules-{old}.jsonl.gz"
        if not keep.exists():
            shutil.copy2(b / "items.jsonl.gz", keep)
        changed = 0
        for i in items:
            new = rules_answers(i, ctx)
            changed += new != i["rules"]
            i["rules"] = new
        with gzip.open(b / "items.jsonl.gz", "wt", encoding="utf-8") as f:
            for i in items:
                f.write(json.dumps(i, ensure_ascii=False) + "\n")
        manifest["rules_rescored"] = {"rules_run": run.name, "rules_version": rules_version(run),
                                      "at": datetime.now(UTC).isoformat(timespec="seconds"),
                                      "previous": keep.name}
        (b / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1))
        print(f"{b.name}: {len(items)} items, rules answers changed in {changed} (run {run.name}, kept {keep.name})")


if __name__ == "__main__":
    main()
