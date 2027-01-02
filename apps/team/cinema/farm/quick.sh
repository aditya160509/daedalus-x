#!/bin/bash
# quick.sh shot wide samples picture...: small looks, one after the other, into out/quick
cd "$(dirname "$0")"; C=../apps/team/cinema; s=$1 w=$2 n=$3; shift 3
who=$(python3 -c "import sys,os; sys.path.insert(0,'$C'); os.environ['FILM']='v3'; import cut; print(cut.V3_WHO['$s'])")
for f in "$@"; do rm -f out/$s/$(printf %04d $f).*; blender/bin/python $C/$who data/car.npz data out $s --run 999 $f $f 1 --wide $w --samples $n 2>&1 | grep -E "in all|Error|error" | grep -v CUEW; blender/bin/python $C/air3.py out/quick out/$s/$(printf %04d $f).exr 2>&1 | grep -E "Error" ; done
