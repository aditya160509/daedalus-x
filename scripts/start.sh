#!/bin/sh
# Start the whole app from one process: build the cockpit if needed, then serve it with the API.
#   scripts/start.sh
#   DAEDALUS_READ_ONLY=1 DAEDALUS_PASSWORD=... DAEDALUS_HOST=0.0.0.0 PORT=8000 scripts/start.sh
set -eu
cd "$(dirname "$0")/.."
[ -f apps/cockpit/out/index.html ] || (cd apps/cockpit && pnpm install --frozen-lockfile && pnpm build)
exec uv run daedalus-api
