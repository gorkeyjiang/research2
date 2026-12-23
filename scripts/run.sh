#!/usr/bin/env bash
set -euo pipefail

PORT=8000
HOST_ADDRESS="0.0.0.0"
SKIP_BUILD=false
RELOAD=false

while [[ $# -gt 0 ]]; do
  case "$1" in
    --port|-p)
      PORT="$2"
      shift 2
      ;;
    --host|-h)
      HOST_ADDRESS="$2"
      shift 2
      ;;
    --skip-build)
      SKIP_BUILD=true
      shift
      ;;
    --reload)
      RELOAD=true
      shift
      ;;
    *)
      echo "未知参数: $1"
      exit 1
      ;;
  esac
done

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

# 1. 初始化 .env
if [[ ! -f ".env" ]]; then
  cp ".env.example" ".env"
  echo "已从 .env.example 创建 .env，请填写 OPENAI_API_KEY 等配置后重启。"
fi

# 2. 创建 Python 虚拟环境
VENV_PYTHON="$ROOT/.venv/bin/python"

if [[ ! -x "$VENV_PYTHON" ]]; then
  echo "创建虚拟环境 .venv 并安装依赖 ..."
  python3 -m venv .venv
  "$VENV_PYTHON" -m pip install --upgrade pip --quiet
  "$VENV_PYTHON" -m pip install -e . --quiet
fi

# 3. 构建前端
if [[ "$SKIP_BUILD" != "true" ]]; then
  DIST_INDEX="$ROOT/frontend/dist/index.html"
  FRONTEND_SRC="$ROOT/frontend/src"
  NEEDS_BUILD=false

  if [[ ! -f "$DIST_INDEX" ]]; then
    NEEDS_BUILD=true
  elif [[ -d "$FRONTEND_SRC" ]]; then
    LATEST_SRC="$(find "$FRONTEND_SRC" -type f -printf '%T@ %p\n' | sort -nr | head -n 1 | cut -d' ' -f2-)"

    if [[ -n "$LATEST_SRC" ]]; then
      SRC_TIME="$(stat -c '%Y' "$LATEST_SRC")"
      DIST_TIME="$(stat -c '%Y' "$DIST_INDEX")"

      if [[ "$SRC_TIME" -gt "$DIST_TIME" ]]; then
        NEEDS_BUILD=true
      fi
    fi
  fi

  if [[ "$NEEDS_BUILD" == "true" ]]; then
    echo "构建前端 ..."
    pushd "$ROOT/frontend" >/dev/null

    if [[ ! -d "node_modules" ]]; then
      npm install --no-audit --no-fund
    fi

    npm run build
    popd >/dev/null
  fi
fi

# 4. 启动后端
export PYTHONPATH="$ROOT/src"

SERVER_ARGS=(
  -m research_agent.server
  --host "$HOST_ADDRESS"
  --port "$PORT"
)

if [[ "$RELOAD" == "true" ]]; then
  SERVER_ARGS+=(--reload)
fi

# 5. 输出局域网地址
LAN_IPS="$(
  ip -4 addr show \
    | grep -oP '(?<=inet\s)\d+(\.\d+){3}' \
    | grep -v '^127\.' \
    | grep -v '^169\.254\.' \
    || true
)"

echo ""
echo "错题学习助手已启动："
echo "  本机访问     http://localhost:$PORT"

if [[ -n "$LAN_IPS" ]]; then
  while IFS= read -r ip; do
    [[ -n "$ip" ]] && echo "  平板/手机    http://$ip:$PORT   （需连同一个 Wi-Fi / 局域网）"
  done <<< "$LAN_IPS"
else
  echo "  平板/手机    http://<本机局域网IP>:$PORT"
fi

echo "  接口文档     http://localhost:$PORT/docs"
echo ""

exec "$VENV_PYTHON" "${SERVER_ARGS[@]}"
