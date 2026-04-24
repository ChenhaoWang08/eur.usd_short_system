cd /Users/chenhaowang/Desktop/projects/exchanger_fpeng

set -a
source .env.live
set +a

export IBKR_PORT="${IBKR_PORT:-7496}"
export PYTHONWARNINGS="ignore::FutureWarning"

./.venv-live/bin/python -m short_eur_system \
  --ibkr-port "$IBKR_PORT" \
  --gate-action approve \
  --ticket-action approve \
  --no-metadata | tee "artifacts/live_runs/live_run_$(TZ=Asia/Shanghai date '+%Y%m%d_%H%M_cst')_clean.json"
