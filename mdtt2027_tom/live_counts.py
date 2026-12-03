"""Live EN/FR counts per source, as the analyses read them (extract.live_entries), from plain JSON."""
import json, sys
from collections import Counter
from tom.config import load_config
from tom.relations.extract import normalized_runs
out = {}
for src, paths in sorted(normalized_runs(load_config()).items()):
    if src == "isced": continue
    seen, newer, c = set(), set(), Counter()
    for p in paths:
        scopes = set()
        with open(p) as f:
            for line in f:
                d = json.loads(line)
                k = d["source_concept_id"]; sc = d.get("scope")
                if k in seen or (sc is not None and sc in newer): continue
                seen.add(k); scopes.add(sc)
                c["concepts"] += 1
                langs = {ls["lang"]: ls for ls in d.get("lang_sections", [])}
                for lg in ("en", "fr"):
                    ls = langs.get(lg)
                    if ls:
                        c[f"terms_{lg}"] += len(ls.get("terms", []))
                        c[f"defs_{lg}"] += len(ls.get("definitions", []))
                        c[f"concepts_def_{lg}"] += bool(ls.get("definitions"))
                if any(r for r in d.get("relations", [])): c["with_stated_relations"] += 1
        newer |= {s for s in scopes if s is not None}
    out[src] = dict(c); print(src, dict(c), flush=True)
json.dump(out, open(sys.argv[1], "w"), indent=1)
