#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_DIR"

export DISPLAY="${DISPLAY:-:0}"

if command -v unclutter >/dev/null 2>&1; then
    unclutter -idle 2 -root >/dev/null 2>&1 &
fi

exec "$HOME/.local/bin/uv" run pi-dashboard
