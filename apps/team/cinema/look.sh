#!/usr/bin/env bash
# Small pictures of the shots on one sheet, three at a time. The quickest way to see what a change did.
#
#   BLENDER=blender/bin/python look.sh <data folder> <new out folder> <wide> <samples> [shot@moment ...]
#
# Without a list: two or three moments of every shot. A log for each lies beside the pictures.
# 480 wide and 14 samples show the light and the framing. 960 and 32 show the surfaces.
set -u
here=$(cd "$(dirname "$0")" && pwd)
export here data=$1 out=$2 wide=$3 samples=$4 python=${BLENDER:-python}
shift 4
[ $# -gt 0 ] || set -- flashes@.15 flashes@.5 flashes@.85 lines@.35 lines@.85 spine@.25 spine@.5 wheel@.3 wheel@.65 \
  wheel@1 above@.4 above@.95 face@.45 face@.75 door@.3 door@.6 door@.9 crest@.4 crest@.5077 crest@.82 half@.4 half@.95 \
  halo@.4 halo@.9 flank@.3 flank@.8 hero@.3 hero@1 stadium@.5 stadium@1 stop@.3 stop@1
mkdir -p "$out"
printf '%s\n' "$@" | xargs -P 3 -I{} bash -c 's=${1%@*} m=${1#*@}
  "$python" "$here/shoot.py" "$data/car.npz" "$data" "$out" "$s" --wide "$wide" --samples "$samples" --at "$m" \
    > "$out/$1.log" 2>&1 || { echo "$1 failed"; tail -3 "$out/$1.log"; }' _ {}
inputs=() names="" n=0 scaled=""
for one in "$@"; do
  file=$(printf '%s/%s-%04.0f.png' "$out" "${one%@*}" "$(echo "${one#*@}*1000" | bc)")
  [ -f "$file" ] || continue
  if "$python" "$here/finish.py" "$out/done" "$file" 2> /dev/null; then file=$out/done/$(basename "$file"); fi
  inputs+=(-i "$file")
  scaled+="[$n]scale=800:340[v$n];" names+="[v$n]" n=$((n + 1))
  echo "$n $(basename "$file") $(grep -oE '[0-9.]+ s$' "$out/$one.log" | tail -1)"
done
if ((n % 2)); then scaled+="color=black:s=800x340:r=1:d=1[v$n];" names+="[v$n]" n=$((n + 1)); fi
ffmpeg -v error -y "${inputs[@]}" -frames:v 1 \
  -filter_complex "$scaled${names}xstack=inputs=$n:grid=2x$((n / 2)):fill=black" "$out/sheet.png"
echo "$out/sheet.png: read left to right, in the order above"
