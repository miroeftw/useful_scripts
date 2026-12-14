"""The syntactic analysis of DOID (EN) and the GDT (FR) before and after a change of the trigger lists: DOID against its
stated restrictions, the GDT by relation type, and which characteristics changed. The new runs go to
data/parser-compare, not data/relations, where they would pass for the newest ones. From the TOM repository:
python trigger_compare.py doid|gdt
An interrupted GDT run moved to "...-gdt-transformer-partial" is compared on the definitions it reached.
"""
import json
import shutil
import sys
from collections import Counter

from tom.config import load_config
from tom.relations import semantic
from tom.relations.evaluate import evaluate_semantic
from tom.relations.extract import latest_relations, live_entries, normalized_runs

MODELS = {"en": "en_core_web_trf", "fr": "fr_dep_news_trf"}
cfg = load_config()
out = cfg.data_dir_path / "parser-compare"
out.mkdir(exist_ok=True)
for name, source, scope, lang in (("gdt", "gdt", None, "fr"), ("doid", "ols", "doid", "en")):
    if name not in sys.argv[1:]:
        continue
    old = latest_relations(cfg, "semantic", source=source)
    new = out / f"{semantic.SEMANTIC_VERSION}-{name}-transformer"
    partial = new.with_name(f"{new.name}-partial")
    if partial.exists() and not new.exists():
        new = partial
    if not new.exists():
        shutil.move(semantic.run(cfg, source, [lang], scope=scope, models=MODELS), new)
    entries = [e for e in live_entries(normalized_runs(cfg, [source])[source]) if scope is None or e.scope == scope]
    if new == partial:  # the definitions are read in order: up to the last concept written, less one batch
        last = {json.loads(x)["concept"] for x in open(new / "characteristics.jsonl") if x.endswith("}\n")}
        entries = entries[:max(i for i, e in enumerate(entries) if e.key in last) - 500]
        print("partial run:", len(entries), "concepts")
    keys = {e.key for e in entries}
    said = {}
    for which, d in (("old", old), ("new", new)):
        rows = [r for r in map(json.loads, (x for x in open(d / "characteristics.jsonl")
                                                                if x.endswith("}\n"))) if r["concept"] in keys and
                r["lang"] == lang]
        said[which] = {(r["concept"], r["filler"], r["definition"]): r for r in rows}
        types = Counter(r["type"] or "untyped" for r in rows)
        print(name, which, d.name, len(rows), "characteristics, typed", len(rows) - types["untyped"],
              dict(types.most_common()))
    changes = Counter()
    with open(out / f"{semantic.SEMANTIC_VERSION}-{name}-changes.jsonl", "w") as f:
        for k in said["old"].keys() | said["new"].keys():
            a, b = said["old"].get(k), said["new"].get(k)
            ta, tb = (x["type"] or "untyped" if x else "absent" for x in (a, b))
            if ta != tb:
                changes[ta, tb] += 1
                f.write(json.dumps({"before": ta, "after": tb, "trigger": (b or a)["trigger"],
                                    "old_trigger": (a or b)["trigger"], "filler": k[1],
                                    "anchor": (b or a)["anchor"], "definition": k[2]}, ensure_ascii=False) + "\n")
    for (a, b), n in changes.most_common(40):
        print(f"   {a:22} -> {b:22} {n}")
    if name == "doid":
        raw = sorted((cfg.raw_dir / "ols").glob("*/doid/en"))[-1]
        r = evaluate_semantic(sorted(raw.glob("classes-*.json")), entries, new)
        print(json.dumps(r, indent=1))
