"""Check that the ArangoDB graph holds exactly what the rebuild's files say (the paper's figures come from the files):
live concepts and definitions per source (figures/live_counts.json), edges per derived run (the `loaded:` line of each
step's log), and the graph's integrity (no retired concepts, no dangling edges, no unused candidates, no orphan
terms; source links to concepts outside the data are listed, not counted as errors). Prints each check with OK or MISMATCH; exit code 1 on any mismatch.

Usage, from the TOM root (needs .env and ArangoDB up): ./venv/bin/python check_db.py [data/rebuild/<RUN>] [--out f.json]
Full scans of ~3M concepts and ~4M edges: about 30 min.
"""
from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

from arango import ArangoClient
from dotenv import load_dotenv

from tom.config import load_config

SOURCES = ["termium", "ols", "iate", "gdt", "agrovoc", "termdat", "franceterme", "eurovoc", "gemet"]
ANSI = re.compile(r"\x1b\[[0-9;]*m")
# the run each step's log loads: its id starts with this prefix
RUN_PREFIX = {"relate-": "rules-", "semantic-": "semantic-", "infer-": "infer-", "synonyms.log": "synonyms-",
              "synonyms-x.log": "synx-"}


def connect():
    load_dotenv(".env")
    c = load_config().arango
    return ArangoClient(hosts=c.url, request_timeout=7200).db(c.database, username=c.username, password=c.password)


def main() -> None:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    out_file = sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else None
    args = [a for a in args if a != out_file]
    runs = sorted(p for p in Path("data/rebuild").iterdir() if (p / "figures").is_dir())
    run = Path(args[0]) if args else runs[-1]
    db = connect()
    failed, results = [], {}

    def q(name, aql):
        t = time.time()
        r = list(db.aql.execute(aql, ttl=7200, max_runtime=7200, stream=False))
        print(f"  ({name}: {time.time() - t:.0f}s)", flush=True)
        results[name] = r
        return r

    def check(what, got, want):
        ok = got == want
        print(f"{'OK      ' if ok else 'MISMATCH'} {what}: db {got:,}" + ("" if ok else f", files {want:,}"), flush=True)
        if not ok:
            failed.append(what)

    # 1. concepts and definitions per source (Table 1)
    live = json.loads((run / "figures/live_counts.json").read_text())
    rows = q("concepts", """FOR c IN concepts FILTER c.retired_by_run == null AND c.source_id != 'candidate'
      COLLECT s = c.source_id AGGREGATE n = COUNT(1),
        cen = SUM(LENGTH(c.lang.en.definitions || []) > 0 ? 1 : 0), cfr = SUM(LENGTH(c.lang.fr.definitions || []) > 0 ? 1 : 0),
        den = SUM(LENGTH(c.lang.en.definitions || [])), dfr = SUM(LENGTH(c.lang.fr.definitions || []))
      RETURN {s, n, cen, cfr, den, dfr}""")
    db_src = {r["s"]: r for r in rows}
    for s in sorted(set(db_src) - set(SOURCES)):
        check(f"{s}: live concepts of a source not in the paper", db_src[s]["n"], 0)
    for s in SOURCES:
        d, f = db_src.get(s, {}), live[s]
        check(f"{s}: concepts", d.get("n", 0), f["concepts"])
        check(f"{s}: definitions EN", d.get("den", 0), f["defs_en"])
        check(f"{s}: definitions FR", d.get("dfr", 0), f["defs_fr"])
        check(f"{s}: concepts with a definition EN", d.get("cen", 0), f["concepts_def_en"])
        check(f"{s}: concepts with a definition FR", d.get("cfr", 0), f["concepts_def_fr"])

    # 2. derived edges per run: what each step's log says it loaded
    want = {}
    for log in sorted((run / "logs").glob("*.log")):
        if any(x in log.name for x in ("termcat", "unesco")):
            continue  # retired sources
        text = ANSI.sub("", log.read_text())
        loaded = re.search(r"loaded: \{[^}]*'loaded': (\d+)", text)
        prefix = next((v for k, v in RUN_PREFIX.items() if log.name.startswith(k)), None)
        ids = set(re.findall(rf"\b{prefix}[a-z-]*\d{{8}}T\d{{6}}Z", text)) if prefix else set()
        if loaded and len(ids) == 1:
            want[ids.pop()] = int(loaded[1])
    got = {r[0]: r[1] for r in q("edges per run", """FOR e IN concept_relations FILTER e.method != 'source'
      COLLECT r = e.run_id WITH COUNT INTO n RETURN [r, n]""")}
    for r in sorted(set(got) | set(want)):
        if not r.startswith("graphmatch"):  # graph matching proposes nothing on the collection (paper)
            check(f"edges of {r}", got.get(r, 0), want.get(r, 0))

    # 3. integrity
    for name, aql in {
        "retired concepts": "FOR c IN concepts FILTER c.retired_by_run != null COLLECT WITH COUNT INTO n RETURN n",
        "derived relations with a missing end": """FOR e IN concept_relations FILTER e.method != 'source'
           FILTER DOCUMENT(e._from) == null OR DOCUMENT(e._to) == null COLLECT WITH COUNT INTO n RETURN n""",
        "relations touching a removed source": """FOR e IN concept_relations FILTER e.source_id IN ['termcat', 'unesco']
           OR e.target_source_id IN ['termcat', 'unesco'] COLLECT WITH COUNT INTO n RETURN n""",
        "has_term with a missing end": """FOR e IN has_term FILTER DOCUMENT(e._from) == null OR DOCUMENT(e._to) == null
           COLLECT WITH COUNT INTO n RETURN n""",
        "from_run with a missing end": """FOR e IN from_run FILTER DOCUMENT(e._from) == null OR DOCUMENT(e._to) == null
           COLLECT WITH COUNT INTO n RETURN n""",
        "term_relations with a missing end": """FOR e IN term_relations FILTER DOCUMENT(e._from) == null
           OR DOCUMENT(e._to) == null COLLECT WITH COUNT INTO n RETURN n""",
        "terms of no concept": """FOR t IN terms FILTER LENGTH(FOR e IN has_term FILTER e._to == t._id LIMIT 1 RETURN 1) == 0
           COLLECT WITH COUNT INTO n RETURN n""",
        "source concepts with no run": """FOR c IN concepts FILTER c.source_id != 'candidate'
           FILTER LENGTH(FOR e IN from_run FILTER e._from == c._id LIMIT 1 RETURN 1) == 0 COLLECT WITH COUNT INTO n RETURN n""",
        "unused candidate concepts": """FOR c IN concepts FILTER c.source_id == 'candidate'
           FILTER LENGTH(FOR e IN concept_relations FILTER e._from == c._id OR e._to == c._id LIMIT 1 RETURN 1) == 0
           COLLECT WITH COUNT INTO n RETURN n""",
        "ingest runs with no concept": """FOR r IN ingest_runs
           FILTER LENGTH(FOR e IN from_run FILTER e._to == r._id LIMIT 1 RETURN 1) == 0 COLLECT WITH COUNT INTO n RETURN n""",
        "removed sources still listed": "FOR s IN sources FILTER s._key IN ['termcat', 'unesco'] COLLECT WITH COUNT INTO n RETURN n",
    }.items():
        check(name, (q(name, aql) or [0])[0], 0)

    # information only: links a source states to concepts it does not publish in the data ingested (OLS subClassOf
    # to a class outside the 221 ontologies, IATE "is related to" outside the domains crawled, FranceTerme "Voir")
    for r in q("source links out of the data", """FOR e IN concept_relations FILTER e.method == 'source'
          FILTER DOCUMENT(e._to) == null COLLECT s = e.source_id WITH COUNT INTO n RETURN [s, n]"""):
        print(f"INFO     {r[0]}: {r[1]:,} stated links to concepts not in the data")
    results["collections"] = {c["name"]: db.collection(c["name"]).count() for c in db.collections()
                              if not c["name"].startswith("_")}
    if out_file:
        Path(out_file).write_text(json.dumps(results, indent=1, default=str))
    print(f"\n{len(failed)} mismatch(es)" + (": " + "; ".join(failed) if failed else ""))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
