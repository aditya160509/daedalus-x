#!/bin/bash
# look.sh <sheet name> <columns> picture...   puts raw pictures through air3 and lays them side by side
cd "$(dirname "$0")"; n=$1 c=$2; shift 2; mkdir -p out/look; (cd out; ../blender/bin/python ../../apps/team/cinema/air3.py look $(for p in "$@"; do [ -f $p.exr ] && echo $p.exr; done)) 2>&1 | grep -i error
montage $(for p in "$@"; do [ -f out/look/$p.png ] && echo "-label $p out/look/$p.png"; done) -geometry 640x+3+3 -tile ${c}x -background '#222' -fill white out/$n.jpg; identify out/$n.jpg
