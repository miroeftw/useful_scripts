# COLING 2027 paper: tables and figures

Scripts that generate the tables and figures of the COLING 2027 paper *Comparability measures for ATE*, from the
results of the comparability_meter experiments.

- Origin: `comparability_meter`, `tools/coling2027_scripts/` (added in commit f3beada, 2026-10-12; moved here
  2026-12-03).
- To run one: copy it to `<comparability_meter>/<paper folder>/scripts/`. Each script reads
  `experiments/*/results*.json` and `data/` from the comparability_meter root (two levels up) and writes to
  `<paper folder>/figures/` or prints LaTeX.
- Needs: Python 3, matplotlib and numpy for the figures.
