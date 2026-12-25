#!/bin/sh
# Upload the results the public site shows (designs, airflow runs, F1 cache) as the release `site-data`.
#   scripts/site-data.sh        needs gh signed in with write access
set -eu
cd "$(dirname "$0")/../data"
parts=$(mktemp -d)
folders=""
for f in designs runs f1 stress factory studies evidence.sqlite3; do
  if [ -e "$f" ]; then folders="$folders $f"; fi
done
# shellcheck disable=SC2086
tar -cz $folders | split -b 1900m - "$parts/part-"
gh release view site-data >/dev/null 2>&1 ||
  gh release create site-data --title "Results shown on the public site" --notes "Made by scripts/site-data.sh" --latest=false
gh release upload site-data "$parts"/part-* --clobber
