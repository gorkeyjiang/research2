#!/usr/bin/env bash
# 一键启动（Ubuntu / 任意 Linux / Git Bash）。
# 这里只负责找到 Python 3.11+，真正的启动逻辑在跨平台的 scripts/run.py 里。
# 用法：./scripts/run.sh [--port 8000] [--host 0.0.0.0] [--skip-build] [--build-only] [--reload]
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

# Git Bash / MSYS / Cygwin：venv 是 Windows 版（Scripts/python.exe），直接找 Windows 的 python
case "$(uname -s 2>/dev/null || echo unknown)" in
  MINGW*|MSYS*|CYGWIN*)
    for candidate in \
      "$ROOT/.venv/Scripts/python.exe" \
      "$(command -v python 2>/dev/null || true)" \
      "$(command -v python3 2>/dev/null || true)"; do
      if [[ -n "$candidate" && -x "$candidate" ]]; then
        exec "$candidate" "$ROOT/scripts/run.py" "$@"
      fi
    done
    echo "未找到 Python：请安装 Python 3.11+（https://www.python.org/）" >&2
    exit 1
    ;;
esac

PYTHON_BIN=""
for candidate in \
  "$ROOT/.venv/bin/python" \
  "$(command -v python3.13 2>/dev/null || true)" \
  "$(command -v python3.12 2>/dev/null || true)" \
  "$(command -v python3.11 2>/dev/null || true)" \
  "$(command -v python3 2>/dev/null || true)" \
  "$(command -v python 2>/dev/null || true)"; do
  if [[ -n "$candidate" && -x "$candidate" ]]; then
    if "$candidate" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)' >/dev/null 2>&1; then
      PYTHON_BIN="$candidate"
      break
    fi
  fi
done

if [[ -z "$PYTHON_BIN" ]]; then
  cat >&2 <<'EOF'
未找到 Python 3.11+。Ubuntu 上可以这样安装：
  Ubuntu 24.04：sudo apt update && sudo apt install -y python3 python3-venv
  Ubuntu 22.04（自带 3.10）：
      sudo add-apt-repository ppa:deadsnakes/ppa && sudo apt update
      sudo apt install -y python3.12 python3.12-venv
EOF
  exit 1
fi

exec "$PYTHON_BIN" "$ROOT/scripts/run.py" "$@"
