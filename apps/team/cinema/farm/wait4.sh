#!/bin/bash
# wait4.sh folder krishnaRun adityaRun: waits until both are done, then fetches
cd "$(dirname "$0")"; until [ "$(for p in "krishna31102004/blender-render-repo $2" "aditya160509/daedalus-x $3"; do set -- $p; gh api repos/$1/actions/runs/$2 --jq .status; done | grep -c completed)" = 2 ]; do sleep 30; done; mkdir -p $1; ./fetch.sh $1 $2 $3
