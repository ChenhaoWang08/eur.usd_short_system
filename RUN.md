cd /Users/chenhaowang/Desktop/projects/exchanger_fpeng

export LSEG_APP_KEY=f0ce6af5e82340ce82375737a9105c92f2c276c4
export IBKR_PORT=7496

./.venv-live/bin/python -m short_eur_system \
  --ibkr-port "$IBKR_PORT" \
  --gate-action approve \
  --ticket-action approve \
  --no-metadata | tee "artifacts/live_runs/live_run_$(TZ=Asia/Shanghai date '+%Y%m%d_%H%M_cst')_manual.json"