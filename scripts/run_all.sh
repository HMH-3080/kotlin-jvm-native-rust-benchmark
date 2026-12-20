#!/usr/bin/env bash
# One-shot pipeline: environment inventory -> clean builds -> checksum verification ->
# steady/cold/startup benchmarks -> GC analysis -> aggregation and Markdown tables.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
python3 scripts/env_inventory.py
python3 scripts/build_all.py
python3 scripts/verify_checksums.py
python3 scripts/run_benchmarks.py "$@"
python3 scripts/gc_analysis.py
python3 scripts/analyze.py
