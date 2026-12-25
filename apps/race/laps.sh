#!/bin/sh
# AI cars lap every real circuit with the real physics and no screen. Fails if one cannot be raced.
set -eu
cd "$(dirname "$0")"
npx vite build --ssr src/dev-laps.ts --outDir node_modules/.laps >/dev/null 2>&1
ids=${*:-$(node -p 'require("./src/track/real-circuits.json").map((c) => c.id).join(" ")')}
out=$(echo "$ids" | tr ' ' '\n' | xargs -P4 -n1 node node_modules/.laps/dev-laps.js | sort -k2)
echo "$out"
! echo "$out" | grep -q '^BAD'
