#!/usr/bin/env bash
# Re-run all measurements against existing release artifacts (no rebuild, no install).
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
python3 scripts/verify_checksums.py
python3 scripts/run_benchmarks.py "$@"
python3 scripts/gc_analysis.py
python3 scripts/analyze.py
