#!/bin/bash
# Upload normalized sources to Kaggle, one private dataset each: a new dataset, or a new version of an existing one.
# From the TOM repository: KAGGLE=/path/to/kaggle upload.sh [SOURCE...]   (default: all nine)
set -euo pipefail
KAGGLE=${KAGGLE:-kaggle}; USER_ID=giovanibabagbeto; TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT
for s in ${@:-gemet eurovoc franceterme agrovoc termdat gdt iate ols termium}; do
  d=$TMP/$s; mkdir "$d"; name=tom-normalized-$s
  tar czf "$d/$name.tar.gz" -C data normalized/"$s"
  echo "{\"title\": \"$name\", \"id\": \"$USER_ID/$name\", \"licenses\": [{\"name\": \"other\"}]}" > "$d/dataset-metadata.json"
  if "$KAGGLE" datasets status "$USER_ID/$name" 2>/dev/null | grep -q ready; then
    "$KAGGLE" datasets version -p "$d" -m "$(date -u +%F)" | tail -1
  else
    "$KAGGLE" datasets create -p "$d" | tail -1
  fi
done
