#!/bin/bash
# 兼容入口：转发到语言无关的内容记录门禁。
set -e
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if command -v py >/dev/null 2>&1 && py -3 -c "import sys" >/dev/null 2>&1; then
  RUNTIME=(py -3)
elif command -v python3 >/dev/null 2>&1 && python3 -c "import sys" >/dev/null 2>&1; then
  RUNTIME=(python3)
elif command -v python >/dev/null 2>&1 && python -c "import sys" >/dev/null 2>&1; then
  RUNTIME=(python)
else
  echo "ERROR H001: 缺少 Harness Python 3 运行时。" >&2
  exit 1
fi

"${RUNTIME[@]}" scripts/harness.py records
