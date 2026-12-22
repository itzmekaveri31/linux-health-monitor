#!/usr/bin/env bash
# Create a virtual environment and install healthmon with development tools.
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.."

command -v python3 >/dev/null 2>&1 || { echo "python3 is required" >&2; exit 1; }

python3 -m venv .venv
# shellcheck disable=SC1091
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"

echo
echo "Installed. Activate the environment with:  source .venv/bin/activate"
echo "Then try:                                   healthmon check"
