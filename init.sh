#!/bin/bash
# POSIX/Git Bash 完整门禁入口；目标项目语言不限，Python 仅用于运行 Harness 控制器。
set -e

ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"

if command -v py >/dev/null 2>&1 && py -3 -c "import sys" >/dev/null 2>&1; then
  RUNTIME=(py -3)
elif command -v python3 >/dev/null 2>&1 && python3 -c "import sys" >/dev/null 2>&1; then
  RUNTIME=(python3)
elif command -v python >/dev/null 2>&1 && python -c "import sys" >/dev/null 2>&1; then
  RUNTIME=(python)
else
  echo "ERROR H001: Harness 需要 Python 3 标准库运行时；目标项目本身可以使用任意语言。" >&2
  exit 1
fi

echo "Harness runtime: ${RUNTIME[*]}"
"${RUNTIME[@]}" scripts/harness.py check
