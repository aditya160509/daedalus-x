#!/usr/bin/env bash
# Makes from the three finished films what the page plays: public/films/*.mp4, and stills of where they rest.
#
#   tools/films.sh <film a.mp4> <film b.mp4> <film c.mp4>
#
# Film B is cut in two where the car hangs open and the page speaks. 1920 wide for large screens if the films are that
# large, 1280 for the others. Run it again when the full render is there: the page itself does not change.
set -eu
cd "$(dirname "$0")/.."
out=public/films quality=${QUALITY:-23}
mkdir -p "$out"
rest=${REST_B:-$(FILM=b python3 -c "import sys; sys.path.insert(0,'cinema'); import cut; print(cut.spans()['close'][0])")}  # an older cut of the film has it elsewhere: REST_B=330 REST_C=543
width() { ffprobe -v error -select_streams v -show_entries stream=width -of csv=p=0 "$1"; }
make() { # name, film, first frame, frames (0: to the end), frame in which it rests (else its last)
  local name=$1 film=$2 first=$3 count=$4 still=${5:-} end="" aend=""
  local from; from=$(python3 -c "print($first/24)")
  [ "$count" -gt 0 ] && end=":end_frame=$((first + count))" aend=":end=$(python3 -c "print(($first+$count)/24)")"
  for wide in 1920 1280 960; do
    [ "$wide" -le "$(width "$film")" ] || continue
    [ "$wide" -eq 960 ] && [ "$(width "$film")" -gt 960 ] && continue
    ffmpeg -v error -y -i "$film" -filter_complex "[0:v]trim=start_frame=$first$end,setpts=PTS-STARTPTS,scale=$wide:-2[v];[0:a]atrim=start=$from$aend,asetpts=PTS-STARTPTS[a]" \
      -map "[v]" -map "[a]" -c:v libx264 -preset slow -crf "$quality" -pix_fmt yuv420p -profile:v high \
      -color_primaries bt709 -color_trc bt709 -colorspace bt709 -c:a aac -b:a 160k -movflags +faststart "$out/$name-$wide.mp4"
  done
  local all=$count; [ "$all" -gt 0 ] || all=$(($(ffprobe -v error -count_packets -select_streams v -show_entries stream=nb_read_packets -of csv=p=0 "$film") - first))
  ffmpeg -v error -y -i "$film" -vf "select='eq(n,${still:-$((first + all - 1))})'" -frames:v 1 -quality 86 "$out/$name-rest.webp"
}
make a "$1" 0 0
make b1 "$2" 0 "$rest"
make b2 "$2" "$rest" 0
# Film C ends in the dark. The page rests on the car the hand has just put down, with the lamp on.
make c "$3" 0 0 "${REST_C:-$(FILM=c python3 -c "import sys; sys.path.insert(0,'cinema'); import cut; print(cut.spans()['low'][0] - 1)")}"
sizes=$(cd "$out" && ls ./*-1920.mp4 > /dev/null 2>&1 && echo "[1920, 1280]" || (ls ./*-1280.mp4 > /dev/null 2>&1 && echo "[1280]" || echo "[960]"))
echo "{ \"sizes\": $sizes }" > content/films.json
ls -la "$out"
