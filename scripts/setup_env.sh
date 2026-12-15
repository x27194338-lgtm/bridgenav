#!/usr/bin/env bash
# One-time setup (Linux, bash). From the repository root:   bash scripts/setup_env.sh
# Creates .venv, installs the pinned dependencies, verifies the bundled input data and runs the
# verification tests (~1-2 min). Requires Python >= 3.11 (validated with 3.12); pick the
# interpreter with   PYTHON=python3.12 bash scripts/setup_env.sh
set -euo pipefail
cd "$(dirname "$0")/.."
PY=${PYTHON:-python3}
"$PY" -c 'import sys; v = sys.version_info; sys.exit(0 if v >= (3, 11) else "Python >= 3.11 required, found %d.%d (set PYTHON=...)" % v[:2]); ' 
"$PY" -m venv .venv || { echo "venv creation failed (Debian/Ubuntu: apt install python3-venv, or use conda; see README.md)"; exit 1; }
# shellcheck disable=SC1091
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip install -r requirements-optional.txt \
  || echo "NOTE: optional package pymaneuvering not installed; its cross-check test will be skipped"
python scripts/download_data.py                  # verifies the bundled input data (no download)
OMP_NUM_THREADS=1 python -m pytest -q tests
echo "setup complete. Next: bash scripts/smoke.sh"
