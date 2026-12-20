#!/usr/bin/env bash
# Full optimization round: prepare Kotlin/Native 2.5.0, build tuned artifacts,
# run the 7-sample final comparison suite + startup, and regenerate comparison tables.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
bash scripts/tune_setup.sh
python3 scripts/tune_build.py
python3 scripts/tune_runner.py steady \
  --profiles jvm_base,jvm_flags_g1,jvm_balanced,jvm_throughput,kn_base,kn_250 \
  --samples 7 --output results/tuned/raw/final_steady.jsonl --suite final
python3 scripts/tune_runner.py startup \
  --profiles jvm_base,jvm_balanced,jvm_jdk25_base,jvm_jdk26_base,kn_base,kn_250,rust_base \
  --runs 25 --output results/tuned/raw/startup.jsonl --suite startup
python3 scripts/tune_runner.py steady --profiles rust_base --samples 7 \
  --output results/tuned/raw/rust_control.jsonl --suite final
python3 scripts/tune_analyze.py
