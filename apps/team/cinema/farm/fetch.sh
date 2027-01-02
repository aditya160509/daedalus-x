#!/bin/bash
# fetch.sh <folder> <run krishna> <run aditya>: takes the finished pictures of both farms as they come
cd "$(dirname "$0")"; mkdir -p "$1/zip"; d=$1
for pair in "krishna31102004/blender-render-repo $2" "aditya160509/daedalus-x $3"; do set -- $pair
  for p in 1 2; do gh api "repos/$1/actions/runs/$2/artifacts?per_page=100&page=$p" --jq '.artifacts[]|[.id,.name]|@tsv'; done | while read id name; do
    [ -f "$d/zip/$name.ok" ] || { gh api "repos/$1/actions/artifacts/$id/zip" > "$d/zip/$name.zip" 2>/dev/null && python3 -m zipfile -e "$d/zip/$name.zip" "$d" && touch "$d/zip/$name.ok" && rm "$d/zip/$name.zip"; }
  done; echo "$1: $(gh api "repos/$1/actions/runs/$2/jobs?per_page=100" --jq '[.jobs[]|.conclusion//.status]|group_by(.)|map("\(.[0]) \(length)")|join(", ")')"
done; echo "pictures: $(ls $d/*/*.png 2>/dev/null | wc -l)"
