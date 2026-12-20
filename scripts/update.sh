#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --no-sync maturin develop
uv run --no-sync python -I tools/generate_mappings.py "$@"
