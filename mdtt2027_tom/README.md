# MDTT 2027 paper (TOM): full rebuild for the paper's figures

Scripts for the MDTT 2027 paper on TOM (Terminology Ontology Manager, `../tom`). They rebuild every layer of TOM from
the frozen raw snapshots (October-November 2026) so that every figure in the paper comes from one commit. A local
step, not part of TOM itself.

- `rebuild.sh [RUN_DIR]`: normalize and load every source run again, then rules, syntactic analysis, synonyms, graph
  matching, homonyms, deduction, conformity, consistency, domains, and the figures (live counts, `eval-rules`,
  `eval-lexical`, `eval-semantic`). Logs, markers and figures go to `tom/data/rebuild/<time>/`; the ArangoDB backup
  (`arangodump`) and the commit used are kept there too. Each step runs under a 12 GB memory cap and is skipped when
  rerun with the same `RUN_DIR`, so a stopped rebuild resumes where it stopped. About 9 hours.
- `live_counts.py OUT.json`: concepts, terms and definitions in English and French per source, as the analyses read
  them (newest run wins, retired scopes dropped). Table 1 of the paper.
- `paper_figures.py [RUN_DIR]`: every figure of the paper from the rebuild's files, no database: LaTeX rows of Tables
  1-3 (sources, rules, semantic relations) and the figures quoted in the text, each with the file it comes from.
  Ranges over sub-rules (R-I6) leave out those with fewer than 50 scored edges.
- `check_db.py [RUN_DIR] [--out f.json]`: checks that ArangoDB holds what the files say: concepts and definitions per
  source, edges per derived run (each step's `loaded:` line), and integrity (no retired concepts, dangling edges,
  unused candidates or orphan terms). Exit code 1 on a mismatch. About 30 min.
- `rescore_rules.py BUNDLE... [--rules-run DIR]`: rewrites the rules' answers in TOM's LLM benchmark bundles
  (`data/llm/bench-*`) from a newer rules run, keeping the model answers (no GPU run); the old items are kept as
  `items.rules-<version>.jsonl.gz`. Then `tom llm score` and `tom llm compare` give Table `tab:llm`. Checked: on
  the bundles' own rules run it reproduces every stored answer. A few minutes.
- `llm_vs_jdm.py`: the LLM stage's French answers (AGROVOC and EuroVoc bundles; the T3 pilot's verdicts,
  `llm-t3-20261102T073553Z`) checked against JeuxDeMots like `tom eval-lexical`: coverage and support per answerer
  (gold, rules, each model, the relation model above its gate). The JeuxDeMots figures of the LLM section. A few minutes.
- `kaggle_semantic/`: the syntactic analysis (`tom semantic`) of the nine sources with the transformer spaCy models
  on a Kaggle T4 (`semantic_full.py`, `kernel-metadata.json`), from two private datasets: TOM's tracked files
  (`tom-src-<date>`) and the normalized JSONL (`tom-normalized-<date>`). The runs come back gzipped; load each with
  `tom semantic SOURCE --from-run RUN --load`. About 4 h 20 min.
- `stage_f1.py [--out f.json]`: what each stage adds on the LLM benchmark's items (the OneJev and genus F1 of the text;
  Figure `fig:stages` no longer uses it):
  precision, recall and F1 of the rules, then with the syntactic analysis, then with the model; genus, relation, and
  the relation questions whose gold is hierarchical (generic). No GPU. About 15 min.
- `conformity_figures.py`: the conformity section (Figure `fig:conformity`, Table `tab:conformity`): verdicts, broken rules, what
  the definition rules still read from non-conforming definitions, and OLS precision by verdict. About 5 min.
- `typed_table.py SCORES`: the data of Figure `fig:stages` and Table `tab:typed-sources`, from
  `tom llm score-typed BUNDLE... --out SCORES` (needs OneJev's answers; 5 min).
- `doid_stated.py RUN`: share of DOID's typed and plain syntactic edges whose target its curators state as a
  restriction (the syntactic-analysis text). A few minutes.

Run `rebuild.sh` from anywhere (or `TOM=/path/to/tom ./rebuild.sh`); run the Python scripts from the TOM root
(`check_db.py` with TOM's venv). Needs TOM's `.env` and Docker.
