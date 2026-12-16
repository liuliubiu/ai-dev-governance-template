#!/usr/bin/env sh
set -eu
git config core.hooksPath .githooks
chmod +x .githooks/pre-commit
printf 'Git hooks enabled. Verify with: git config --get core.hooksPath\n'
