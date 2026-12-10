#!/bin/bash
# Full TOM rebuild from the frozen raw snapshots, for the MDTT 2027 paper's figures.
# Usage: rebuild.sh [RUN_DIR]   (default: a new TOM/data/rebuild/<time>; give an existing one to resume)
# Each step runs under a memory cap and writes a marker when it succeeds; a rerun skips finished steps.
set -uo pipefail
TOM=${TOM:-/home/eftw/Desktop/experiments/tom}
HERE=$(cd "$(dirname "$0")" && pwd)
cd "$TOM" || exit 1
set -a; . <(grep "^ARANGO_" .env); set +a  # the database settings only; tom reads its own secrets
RUN=${1:-data/rebuild/$(date -u +%Y%m%dT%H%M%SZ)}
mkdir -p "$RUN/done" "$RUN/logs" "$RUN/figures"
CAP="systemd-run --user --scope -q -p MemoryMax=12G -p MemorySwapMax=0"
SOURCES="gemet eurovoc franceterme agrovoc termdat gdt iate ols termium"  # smallest first; TERMCAT and UNESCO
# retired 2026-12-04 (tom retire-source: terms only in EN/FR)

step() {  # step NAME COMMAND...: run once, logged, capped; stop the rebuild on failure
  local name=$1; shift
  [ -e "$RUN/done/$name" ] && { echo "skip $name"; return 0; }
  echo "=== $(date +%H:%M:%S) $name: $*"
  if $CAP /usr/bin/time -f "%e s, %M KB peak" "$@" > "$RUN/logs/$name.log" 2>&1; then
    tail -1 "$RUN/logs/$name.log"; touch "$RUN/done/$name"
  else
    echo "FAILED $name (log: $RUN/logs/$name.log)"; tail -5 "$RUN/logs/$name.log"; exit 1
  fi
}
soft() {  # soft NAME COMMAND...: as step, but a failure is logged and the rebuild goes on (figures only)
  local name=$1; shift
  [ -e "$RUN/done/$name" ] && return 0
  if $CAP "$@" > "$RUN/logs/$name.log" 2>&1; then touch "$RUN/done/$name"; else echo "failed (kept going): $name"; fi
}
tom() { echo ./venv/bin/tom "$@"; }  # for readability below: step NAME $(tom ...)

# 0. database up, backup, code version
docker compose up -d arangodb >/dev/null && until curl -sf -u "$ARANGO_USER:$ARANGO_PASSWORD" \
  "$ARANGO_URL/_api/version" >/dev/null; do sleep 2; done
if [ ! -e "$RUN/done/backup" ]; then
  docker compose exec -T arangodb arangodump --server.password "$ARANGO_PASSWORD" --all-databases true \
    --output-directory /tmp/dump --overwrite true > "$RUN/logs/backup.log" 2>&1 &&
  docker compose cp arangodb:/tmp/dump "$RUN/arangodump" >> "$RUN/logs/backup.log" 2>&1 &&
  docker compose exec -T arangodb rm -rf /tmp/dump && touch "$RUN/done/backup" || { echo "FAILED backup"; exit 1; }
fi
{ date -u +%FT%TZ; git log -1 --format="%H %s"; git status --short; } >> "$RUN/commit.txt"  # one entry per (re)start

# 1-2. normalize every raw run that has a normalized file, then load them oldest first (newer runs retire older)
for s in $SOURCES; do
  for f in $(ls data/normalized/$s/*.jsonl | sort); do r=$(basename "$f" .jsonl)
    step "normalize-$r" $(tom normalize $s --run $r)
  done
done
for s in $SOURCES; do
  for f in $(ls data/normalized/$s/*.jsonl | sort); do r=$(basename "$f" .jsonl)
    step "load-$r" $(tom load $s --run $r)
  done
done
step domains-apply $(tom domains apply)

# 3-4. definition rules, then the syntactic analysis, per source
for s in $SOURCES; do step "relate-$s" $(tom relate $s --load); done
for s in $SOURCES; do step "semantic-$s" $(tom semantic $s --load); done

# 5. synonyms, graph matching, homonyms
step synonyms $(tom synonyms --load)
step synonyms-x $(tom synonyms --cross-source --load)
step match-graphs $(tom match-graphs --load)
for l in en fr; do step "homonyms-$l" $(tom homonyms --lang $l); done

# 6. deduction, conformity, consistency
for s in $SOURCES; do step "infer-$s" $(tom infer $s --load); done
for s in $SOURCES; do step "conformity-$s" $(tom conformity $s --load); done
for s in $SOURCES; do step "consistency-$s" $(tom consistency $s --load); done

# 7. domains from links, corpus index
step domains-infer $(tom domains infer)
step domains-index $(tom domains index)

# 8. figures: live counts and evaluations (outputs also kept in each run's folder)
soft live-counts ./venv/bin/python "$HERE/live_counts.py" "$RUN/figures/live_counts.json"
for s in ols agrovoc gemet eurovoc iate; do soft "eval-rules-$s" $(tom eval-rules $s); done
for s in $SOURCES; do soft "eval-wordnet-$s" $(tom eval-lexical $s --resource wordnet); done
for s in $SOURCES; do soft "eval-jdm-$s" $(tom eval-lexical $s --resource jdm); done
soft eval-semantic-doid $(tom eval-semantic --ontology doid)
cp "$RUN"/logs/eval-*.log "$RUN"/logs/live-counts.log "$RUN/figures/" 2>/dev/null
for s in termcat unesco; do mkdir -p "$RUN/figures/removed"; mv "$RUN"/figures/eval-*-$s.log "$RUN/figures/removed/" 2>/dev/null; done
echo "=== $(date +%H:%M:%S) done: $RUN"
