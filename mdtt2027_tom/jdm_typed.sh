#!/bin/bash
# JeuxDeMots' causes, places, materials, products and opposites, in an index of their own (data/lexical/jdm-typed), made
# from the same dump as TOM's index of kinds and parts (docs/lexical-resources.md), with the same weights (|w| >= 25).
# From the TOM repository: jdm_typed.sh DUMP.zip [TARGET]
# 1 senses, 19 lemmas (for lookups); 7 anto; 15/28 lieu; 30/31 lieu of an action; 41 conseq, 42 causatif;
# 50/51 object>mater; 53 make, 54 product_of; 108/132 symptoms
set -euo pipefail
zip=$1 target=${2:-data/lexical/jdm-typed}
tmp=$(mktemp -d -p "$(dirname "$zip")")
unzip -p "$zip" | LC_ALL=C mawk -F'|' -v out="$tmp" '
  BEGIN { n = split("1 19 7 15 28 30 31 41 42 50 51 53 54 108 132", a, " "); for (i = 1; i <= n; i++) keep["t=" a[i]] = 1 }
  /^\/\/ -- RELATIONS/ { rels = 1; next }
  rels { if ($4 in keep) { w = substr($5, 3) + 0
           if (w >= 25 || w <= -25) print substr($4, 3) "\t" substr($2, 4) "\t" substr($3, 4) "\t" w > (out "/rels.tsv") }
         next }
  match($0, /"\|t=1\|w=-?[0-9]+/) {
    s = index($0, "|n=\""); name = substr($0, s + 4, RSTART - s - 4); gsub(/\t/, " ", name)
    print substr($1, 5) "\t" name "\t" substr($0, RSTART + 8, RLENGTH - 8) > (out "/nodes.tsv") }'
wc -l "$tmp"/*.tsv; cut -f1 "$tmp/rels.tsv" | sort | uniq -c
./venv/bin/python -c "import sys; from pathlib import Path; from tom.lexical.jdm import build; print(build(Path(sys.argv[1]), Path(sys.argv[2])))" "$tmp" "$target"
rm "$tmp"/nodes.tsv "$tmp"/rels.tsv && rmdir "$tmp"
