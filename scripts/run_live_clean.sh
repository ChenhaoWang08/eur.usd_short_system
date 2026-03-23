#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

if [[ -f .env.live ]]; then
  set -a
  # shellcheck disable=SC1091
  source .env.live
  set +a
fi

: "${LSEG_APP_KEY:?LSEG_APP_KEY is required. Add it to .env.live or export it before running.}"
export IBKR_PORT="${IBKR_PORT:-7496}"
export PYTHONWARNINGS="${PYTHONWARNINGS:-ignore::FutureWarning}"

PYTHON_BIN="${PYTHON_BIN:-$ROOT_DIR/.venv-live/bin/python}"
if [[ ! -x "$PYTHON_BIN" ]]; then
  PYTHON_BIN="python3"
fi

artifact_dir="$ROOT_DIR/artifacts/live_runs"
mkdir -p "$artifact_dir"
timestamp="$(TZ=Asia/Shanghai date '+%Y%m%d_%H%M_cst')"
artifact_path="$artifact_dir/live_run_${timestamp}_clean.json"

if [[ $# -eq 0 ]]; then
  run_args=(--gate-action approve --ticket-action approve)
else
  run_args=("$@")
fi

"$PYTHON_BIN" -m short_eur_system --ibkr-port "$IBKR_PORT" --no-metadata "${run_args[@]}" | tee "$artifact_path"
