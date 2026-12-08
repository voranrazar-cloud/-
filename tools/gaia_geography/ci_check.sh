#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
python -m pip install --only-binary=:all: numpy==2.2.6 Pillow==11.3.0
python verify_github_baseline.py
python -m unittest -v
