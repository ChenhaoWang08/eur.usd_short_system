#!/usr/bin/env bash
set -euo pipefail

if python3 -c "import pytest" >/dev/null 2>&1; then
  python3 -m pytest tests/unit tests/integration tests/replay "$@"
else
  pytest tests/unit tests/integration tests/replay "$@"
fi
