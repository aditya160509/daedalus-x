#!/usr/bin/env bash
# Makes from the finished films what the page plays: one film without a stop, the entrance, and the pictures of the hand.
#
#   tools/films.sh <film a> <film b> <film c> [film d, for its five lamps before film c] [entrance]
#
# 1920 wide for large screens if the films are that large, 1280 for the others. Nothing else on the page changes.
# QUICK=1: rough films of any size, made 1280 wide as fast as it goes.
set -eu
cd "$(dirname "$0")/.."
out=public/films a=$1 b=$2 c=$3 d=${4:-} e=${5:-}
mkdir -p "$out/hand"; rm -f "$out"/*.mp4 "$out"/*.webp "$out"/hand/*
at() { FILM=$1 python3 -Bc "import sys; sys.path.insert(0,'cinema'); import cut; print(cut.spans()['$2'][$3])"; }
width() { ffprobe -v error -select_streams v -show_entries stream=width -of csv=p=0 "$1"; }
sizes="1920 1280" speed="-preset slow -crf 22" sharp=""
if [ -n "${QUICK:-}" ]; then sizes=1280 speed="-preset veryfast -crf 23" sharp=",cas=0.45"; fi
code() { ffmpeg -v error -y "$@"; }
form="-pix_fmt yuv420p -profile:v high -color_primaries bt709 -color_trc bt709 -colorspace bt709 -c:a aac -b:a 160k -movflags +faststart"
for w in $sizes; do
  h=$((w * 408 / 960 / 2 * 2)) in=(-i "$a" -i "$b" -i "$c") n=3 lamps="" order="[v0][v1][v2]" sound="[s0][s1]acrossfade=d=0.04[x1];[x1][s2]acrossfade=d=0.04[s]"
  if [ -n "$d" ]; then
    from=$(at d lamps 0) in+=(-i "$d") n=4 order="[v0][v1][v3][v2]"
    lamps="[3:v]trim=start_frame=$from,setpts=PTS-STARTPTS,scale=$w:$h:flags=lanczos,setsar=1,fps=24[v3];[3:a]atrim=start=$(python3 -c "print($from/24)"),asetpts=PTS-STARTPTS,aresample=44100[s3];"
    sound="[s0][s1]acrossfade=d=0.04[x1];[x1][s3]acrossfade=d=0.04[x2];[x2][s2]acrossfade=d=0.04[s]"
  fi
  graph=$lamps
  if [ -n "$e" ]; then  # the entrance goes in front of it all: its last picture is white, as the first of film A
    in+=(-i "$e") order="[ve]$order" sound="[se]${sound/\[s0\]\[s1\]acrossfade=d=0.04\[x1\]/[s0]acrossfade=d=0.04[x0];[x0][s1]acrossfade=d=0.04[x1]}"
    graph+="[$n:v]scale=$w:$h:flags=lanczos$sharp,setsar=1,fps=24[ve];[$n:a]aresample=44100[se];" n=$((n + 1))
  fi
  for k in 0 1 2; do graph+="[$k:v]scale=$w:$h:flags=lanczos$sharp,setsar=1,fps=24[v$k];[$k:a]aresample=44100[s$k];"; done
  heard="[s]"
  if [ -n "$d" ]; then  # the lamps go out, and somebody calls it over the loudspeakers, into the first pictures of film C
    long=0; for file in $e "$a" "$b"; do long="$long+$(ffprobe -v error -select_streams v -show_entries stream=duration -of csv=p=0 "$file")"; done
    from_=$(python3 -c "print(round(1000*($long+103/24)))")
    in+=(-i cinema/call.mp3)
    sound+=";[$n:a]aresample=44100,volume=0.9,adelay=$from_:all=1[call];[s][call]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[all]" heard="[all]"
  fi
  code "${in[@]}" -filter_complex "$graph${order}concat=n=$n:v=1[v];$sound" -map "[v]" -map "$heard" -c:v libx264 $speed $form "$out/film-$w.mp4"
done
desk=$(at c desk 0) hand=$(at c desk 1)
code -i "$c" -vf "trim=start_frame=$desk:end_frame=$((desk + hand)),scale=1280:-2:flags=lanczos$sharp" -fps_mode passthrough -f image2 -c:v libwebp -quality 74 -start_number 0 "$out/hand/%03d.webp"
echo "{ \"sizes\": [${sizes// /, }], \"hand\": $hand, \"entry\": $([ -n "$e" ] && echo true || echo false), \"read\": $(python3 -B tools/read.py $([ -n "$e" ] && echo 1 || echo 0) $([ -n "$d" ] && echo 1 || echo 0) $(ffprobe -v error -count_packets -select_streams v -show_entries stream=nb_read_packets -of csv=p=0 "$a")) }" > content/films.json
du -sh "$out"; cat content/films.json
