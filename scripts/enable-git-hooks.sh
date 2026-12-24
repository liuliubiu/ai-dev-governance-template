#!/usr/bin/env sh
set -eu
if command -v python >/dev/null 2>&1; then exec python -m tools.dev.doctor --enable-hooks; fi
exec python3 -m tools.dev.doctor --enable-hooks
