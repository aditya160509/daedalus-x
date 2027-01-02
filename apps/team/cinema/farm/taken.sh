#!/bin/bash
# taken.sh <part> <repository of the other farm> <its workflow file> <who wins a draw: us|them>
# says "yes" when the other farm began this part before us. Both read the same two times from the same clock, so they can never leave it to
# each other. In doubt: no, a picture twice is better than none.
n=$1
at() { for p in 1 2 3; do  # when a part began that is still at work or has been finished
  v=$(gh api "repos/$1/actions/runs/$2/jobs?per_page=100&page=$p" --jq ".jobs[] | select(.name == \"part $n\") | select(.status == \"in_progress\" or .conclusion == \"success\") | .started_at | fromdate" 2>/dev/null | head -1)
  [ -n "$v" ] && { echo "$v"; return; }; done; }
run=$(gh api "repos/$2/actions/workflows/$3/runs?per_page=3" 2>/dev/null | TITLE="$TITLE" jq -r '[.workflow_runs[] | select((.head_commit.message | split("\n")[0]) == env.TITLE) | select((.created_at|fromdate) > (now - 21600))][0].id // empty')
[ -n "$run" ] || { echo no; exit; }
theirs=$(at "$2" "$run"); ours=$(at "$GITHUB_REPOSITORY" "$GITHUB_RUN_ID")
if [ -z "$theirs" ] || [ -z "$ours" ]; then echo no
elif [ "$theirs" -lt "$ours" ]; then echo yes
elif [ "$theirs" = "$ours" ] && [ "$4" = them ]; then echo yes
else echo no; fi
