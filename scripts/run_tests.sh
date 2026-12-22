#!/usr/bin/env bash
# Run the Python test-suite and the Bash tests.
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.."

echo "==> Python tests"
python3 -m pytest

echo
echo "==> Bash tests"
bash tests/shell/test_health_check.sh

if command -v shellcheck >/dev/null 2>&1; then
  echo
  echo "==> shellcheck"
  shellcheck scripts/*.sh tests/shell/*.sh
else
  echo
  echo "shellcheck not installed; skipping static analysis of shell scripts."
fi
