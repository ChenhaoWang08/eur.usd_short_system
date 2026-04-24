#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

PYTHON_BIN="${PYTHON_BIN:-$ROOT_DIR/.venv-live/bin/python}"
if [[ ! -x "$PYTHON_BIN" ]]; then
  PYTHON_BIN="python3"
fi

artifact_dir="$ROOT_DIR/artifacts/manual_runs"
mkdir -p "$artifact_dir"
timestamp="$(TZ=Asia/Shanghai date '+%Y%m%d_%H%M_cst')"
artifact_path="$artifact_dir/manual_run_${timestamp}.json"

if [[ $# -eq 0 ]]; then
  run_args=(
    --input examples/sample_payload.json
    --gate-action approve
    --ticket-action approve
  )
else
  run_args=("$@")
fi

"$PYTHON_BIN" -m short_eur_system.manual_launcher --no-metadata "${run_args[@]}" | tee "$artifact_path"
