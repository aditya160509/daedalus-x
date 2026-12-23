#!/usr/bin/env bash
# Installs dependencies when a Claude Code cloud session starts; does nothing on a local machine.
set -euo pipefail
[ "${CLAUDE_CODE_REMOTE:-}" = "true" ] || exit 0
cd "$(dirname "$0")/.."

# build123d and VTK load these at import; slim Linux images lack them.
if ! ldconfig -p | grep 'libGL\.so\.1' >/dev/null || ! ldconfig -p | grep 'libXrender\.so\.1' >/dev/null; then
  sudo=$([ "$(id -u)" = 0 ] || echo sudo)
  $sudo apt-get update -qq && $sudo apt-get install -y -qq libgl1 libxrender1
fi

command -v uv >/dev/null || pip install --quiet uv
command -v pnpm >/dev/null || npm install --global --silent pnpm

uv sync --locked
pnpm --dir apps/cockpit install --frozen-lockfile
