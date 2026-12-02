#!/usr/bin/env bash
# ==============================================================================
# CodexCompatibilitas — codex-bench (Laboratorio Energía vs. Fluidez)
# Uso:
#   ./codex-bench.sh --dry-run
#   sudo -E ./codex-bench.sh --quick
#   sudo -E ./codex-bench.sh
# ==============================================================================
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec python3 "$DIR/bench/bench_runner.py" "$@"
