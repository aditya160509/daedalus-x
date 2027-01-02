#!/bin/bash
# one.sh shot picture [wide] [samples]: one finished picture exactly as the farm makes it (render, then air) -> out/done/
cd "$(dirname "$0")"; C=../apps/team/cinema
read -r who n < <(python3 -c "
import sys; sys.path.insert(0,'$C'); import os; os.environ['FILM']='v3'; import cut; print(cut.V3_WHO.get('$1','shoot.py'), cut.V3['$1'][1])")
rm -f out/$1/$(printf %04d $2).*  # take.py skips a picture that is there, even when the code is newer
blender/bin/python $C/$who data/car.npz data out $1 --run $n $2 $2 1 --wide ${3:-960} --samples ${4:-12} 2>&1 | grep -v CUEW | tail -1
blender/bin/python $C/air3.py out/done out/$1/$(printf %04d $2).exr 2>&1 | grep -v CUEW | tail -1; find out/done -name "*$1*" -newermt '-1 minute'
