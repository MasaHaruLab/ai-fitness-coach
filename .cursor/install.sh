#!/usr/bin/env bash
# Idempotent Cloud Agent bootstrap for AI Fitness Coach (Tier 0).
# Creates the phone-app virtualenv and installs its only dependency (Flask).
set -euo pipefail

cd "$(dirname "$0")/.."

# The default base image ships python3 but may lack the venv/ensurepip bits.
# Only reach for apt when creating a venv actually fails.
if ! python3 -m venv --help >/dev/null 2>&1 \
   || ! python3 -m venv /tmp/.venv_probe >/dev/null 2>&1; then
  echo "python3 venv support missing; installing python3-venv..."
  sudo apt-get update -qq
  sudo apt-get install -y python3-venv
fi
rm -rf /tmp/.venv_probe

# Recreate the app virtualenv so installs are reproducible.
rm -rf app/.venv
python3 -m venv app/.venv
app/.venv/bin/pip install --upgrade pip
app/.venv/bin/pip install -r app/requirements.txt

echo "Install complete. Flask $(app/.venv/bin/python -c 'import flask; print(flask.__version__)') ready."
