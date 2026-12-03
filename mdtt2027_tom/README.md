# MDTT 2027 paper (TOM): full rebuild for the paper's figures

Scripts for the MDTT 2027 paper on TOM (Terminology Ontology Manager, `../tom`). They rebuild every layer of TOM from
the frozen raw snapshots (October-November 2026) so that every figure in the paper comes from one commit. A local
step, not part of TOM itself.

- `rebuild.sh [RUN_DIR]`: normalize and load every source run again, then rules, semantic analysis, synonyms, graph
  matching, homonyms, deduction, conformity, consistency, domains, and the figures (live counts, `eval-rules`,
  `eval-lexical`, `eval-semantic`). Logs, markers and figures go to `tom/data/rebuild/<time>/`; the ArangoDB backup
  (`arangodump`) and the commit used are kept there too. Each step runs under a 12 GB memory cap and is skipped when
  rerun with the same `RUN_DIR`, so a stopped rebuild resumes where it stopped. About 9 hours.
- `live_counts.py OUT.json`: concepts, terms and definitions in English and French per source, as the analyses read
  them (newest run wins, retired scopes dropped). Table 1 of the paper.

Run from anywhere: `./rebuild.sh` (or `TOM=/path/to/tom ./rebuild.sh`). Needs TOM's `.env` and Docker.
