#!/usr/bin/env bash
# Makes from the finished films what the page plays: public/films/*.mp4, the pictures of the hand, and stills.
#
#   tools/films.sh <film a> <film b> <film c> [film d]
#
# Film C is cut in three: up to the card on the desk (film D's five lamps go in front of it), the hand as single pictures
# that follow the scroll, and the end for the bottom of the page. Film D: the watch of the entry, and the lamps.
# 1920 wide for large screens if the films are that large, 1280 for the others. Nothing else on the page changes.
set -eu
cd "$(dirname "$0")/.."
out=public/films quality=${QUALITY:-23}
mkdir -p "$out/hand"; rm -f "$out"/*.mp4 "$out"/*.webp "$out"/hand/*
at() { FILM=$1 python3 -Bc "import sys; sys.path.insert(0,'cinema'); import cut; print(cut.spans()['$2'][$3])"; }
width() { ffprobe -v error -select_streams v -show_entries stream=width -of csv=p=0 "$1"; }
sizes() { local w; w=$(width "$1"); if [ "$w" -ge 1920 ]; then echo 1920 1280; elif [ "$w" -ge 1280 ]; then echo 1280; else echo "$w"; fi; }
part() { echo "[$1:v]trim=start_frame=$2:end_frame=$3,setpts=PTS-STARTPTS[v$4];[$1:a]atrim=start=$(python3 -c "print($2/24)"):end=$(python3 -c "print($3/24)"),asetpts=PTS-STARTPTS[a$4]"; }
make() { # name, filter that ends in [v][a], inputs...
  local name=$1 graph=$2; shift 2; local in=(); for f in "$@"; do in+=(-i "$f"); done
  for wide in $(sizes "$1"); do
    ffmpeg -v error -y "${in[@]}" -filter_complex "$graph;[v]scale=$wide:-2[o]" -map "[o]" -map "[a]" -c:v libx264 -preset slow -crf "$quality" -pix_fmt yuv420p \
      -profile:v high -color_primaries bt709 -color_trc bt709 -colorspace bt709 -c:a aac -b:a 160k -movflags +faststart "$out/$name-$wide.mp4"
  done
}
still() { ffmpeg -v error -y -i "$2" -vf "select='eq(n,$3)'" -frames:v 1 -quality 86 "$out/$1.webp"; }
a=$1 b=$2 c=$3 d=${4:-}
desk=$(at c desk 0) hand=$(at c desk 1) low=$(at c low 0)
make a "[0:v]null[v];[0:a]anull[a]" "$a"
make b "[0:v]null[v];[0:a]anull[a]" "$b"
make end "$(part 0 "$low" 99999 x);[vx]null[v];[ax]anull[a]" "$c"
if [ -n "$d" ]; then
  lamps=$(at d lamps 0)
  make entry "$(part 0 0 "$lamps" x);[vx]null[v];[ax]anull[a]" "$d"
  w=$(width "$c") h=$(($(width "$c") * 40 / 94 / 2 * 2)); h=$(ffprobe -v error -select_streams v -show_entries stream=height -of csv=p=0 "$c")
  make c "$(part 1 "$lamps" 99999 x);$(part 0 0 "$desk" y);[vx]scale=$w:$h,setsar=1[vz];[vy]setsar=1[vw];[vz][ax][vw][ay]concat=n=2:v=1:a=1[v][a]" "$c" "$d"
else
  make c "$(part 0 0 "$desk" x);[vx]null[v];[ax]anull[a]" "$c"
fi
ffmpeg -v error -y -i "$c" -vf "trim=start_frame=$desk:end_frame=$((desk + hand)),scale='min(1280,iw)':-2" -fps_mode passthrough -f image2 -c:v libwebp -quality 74 -start_number 0 "$out/hand/%03d.webp"
still a-rest "$a" $(($(ffprobe -v error -count_packets -select_streams v -show_entries stream=nb_read_packets -of csv=p=0 "$a") - 1)); still b-first "$b" 0; still b-rest "$b" $(($(ffprobe -v error -count_packets -select_streams v -show_entries stream=nb_read_packets -of csv=p=0 "$b") - 1)); still c-rest "$c" $((desk - 1))
echo "{ \"sizes\": [$(sizes "$a" | tr ' ' ',')], \"hand\": $hand, \"entry\": $([ -n "$d" ] && echo true || echo false) }" > content/films.json
du -sh "$out"; cat content/films.json
