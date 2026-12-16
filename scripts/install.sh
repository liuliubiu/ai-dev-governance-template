#!/usr/bin/env sh
set -eu

# Pick an available Python interpreter: py/python on Windows, python3 on Unix.
PY=""
for candidate in python3 python py; do
  if command -v "$candidate" >/dev/null 2>&1; then
    PY="$candidate"
    break
  fi
done
if [ -z "$PY" ]; then
  printf 'No Python interpreter found. Install Python 3.10 or newer.\n' >&2
  exit 1
fi

"$PY" -m venv .venv

# Windows virtualenvs use Scripts/, Unix uses bin/.
if [ -x .venv/bin/python ]; then
  VENV_PY=.venv/bin/python
elif [ -x .venv/Scripts/python.exe ]; then
  VENV_PY=.venv/Scripts/python.exe
else
  printf 'Virtual environment creation failed: no interpreter inside .venv.\n' >&2
  exit 1
fi

"$VENV_PY" -m pip install --upgrade pip
"$VENV_PY" -m pip install -r requirements.txt
# Make packages under src/ importable (e.g. `import core`).
"$VENV_PY" -m pip install -e .
"$VENV_PY" -m tools.architecture.generate
"$VENV_PY" -m tools.architecture.validate
"$VENV_PY" -m unittest discover -s tests -v

printf '\nSetup complete. Initialize or inspect Git separately, then enable .githooks after the baseline commit.\n'
