#!/bin/bash
# r.sh program wide samples shot@t...   renders in the background, log in out/log/
cd "$(dirname "$0")"; mkdir -p out/log; p=$1 w=$2 n=$3; shift 3
for a in "$@"; do s=${a%@*} t=${a#*@}; blender/bin/python ../apps/team/cinema/$p data/car.npz data out $s --at $t --wide $w --samples $n > out/log/$s-$t.log 2>&1; grep -E 'in all|Error|error' out/log/$s-$t.log | grep -v CUEW | tail -2 >> out/log/all.txt; done
