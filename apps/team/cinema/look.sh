#!/usr/bin/env bash
# Small pictures of every shot on one sheet, two at a time. The quickest way to see what a change did.
#
#   BLENDER=blender/bin/python apps/team/cinema/look.sh <data folder> <new out folder> [wide] [samples]
#
# <data folder> holds car.npz, crest.png and mark.png. A log for each shot lies beside the pictures.
# 480 wide and 14 samples show the light and the framing. 960 and 32 show the surfaces.
set -u
here=$(cd "$(dirname "$0")" && pwd)
data=$1 out=$2 wide=${3:-640} samples=${4:-24} python=${BLENDER:-python}
mkdir -p "$out"

shot() {
  local name=$1
  shift
  "$python" "$here/shoot.py" "$data/car.npz" "$data" "$out" "$name" --wide "$wide" \
    --samples "$samples" --at "$@" > "$out/$name.log" 2>&1 || echo "$name failed, see $out/$name.log"
}

(shot lines .7; shot spine .5; shot wheel .5; shot face .6; shot crest .3 .51) &
(shot above .5; shot door .6; shot out .1 .5 .9) &
wait

inputs=() scaled="" names="" n=0
for file in "$out"/*-[0-9]*.png; do
  inputs+=(-i "$file")
  scaled+="[$n]scale=960:408[v$n];"
  names+="[v$n]"
  n=$((n + 1))
  echo "$n $(basename "$file")"
done
if ((n % 2)); then  # the grid has no holes
  scaled+="color=black:s=960x408:r=1:d=1[v$n];"
  names+="[v$n]"
  n=$((n + 1))
fi
ffmpeg -v error -y "${inputs[@]}" -frames:v 1 \
  -filter_complex "$scaled${names}xstack=inputs=$n:grid=2x$(((n + 1) / 2)):fill=black" "$out/sheet.png"
echo "$out/sheet.png: read left to right, in the order above"
