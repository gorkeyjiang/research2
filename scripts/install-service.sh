#!/usr/bin/env bash
# 用 systemd 用户服务让后端开机自启（Linux）。对应 Windows 的 scripts/install-service.ps1。
#   ./scripts/install-service.sh              # 安装并立即启动（默认 8000 端口）
#   ./scripts/install-service.sh --port 8080
#   ./scripts/install-service.sh --remove     # 卸载
set -euo pipefail

PORT=8000
REMOVE=false
SERVICE_NAME="mistake-tutor"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --port|-p) PORT="${2:?缺少端口号}"; shift 2 ;;
    --remove) REMOVE=true; shift ;;
    -h|--help) echo "用法: $0 [--port 8000] [--remove]"; exit 0 ;;
    *) echo "未知参数: $1" >&2; exit 1 ;;
  esac
done

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
UNIT_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
UNIT_FILE="$UNIT_DIR/${SERVICE_NAME}.service"

if [[ "$REMOVE" == "true" ]]; then
  systemctl --user disable --now "${SERVICE_NAME}.service" 2>/dev/null || true
  rm -f "$UNIT_FILE"
  systemctl --user daemon-reload 2>/dev/null || true
  echo "已移除 systemd 用户服务 ${SERVICE_NAME}"
  exit 0
fi

if ! command -v systemctl >/dev/null 2>&1; then
  echo "未找到 systemctl：这台机器不是用 systemd 启动的（容器 / WSL1 等）。" >&2
  echo "可以改用：nohup ./scripts/run.sh --skip-build >/tmp/mistake-tutor.log 2>&1 &" >&2
  exit 1
fi

VENV_PY="$ROOT/.venv/bin/python"
if [[ ! -x "$VENV_PY" ]]; then
  echo "尚未创建虚拟环境：请先运行一次 ./scripts/run.sh（看到启动信息后 Ctrl+C 停止），再重新执行本脚本。" >&2
  exit 1
fi

mkdir -p "$UNIT_DIR"
cat > "$UNIT_FILE" <<EOF
[Unit]
Description=错题学习助手（Mistake Tutor）
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
WorkingDirectory=${ROOT}
Environment=PYTHONPATH=${ROOT}/src
Environment=PYTHONUNBUFFERED=1
ExecStart=${VENV_PY} -m research_agent.server --host 0.0.0.0 --port ${PORT}
Restart=always
RestartSec=3

[Install]
WantedBy=default.target
EOF

systemctl --user daemon-reload
systemctl --user enable --now "${SERVICE_NAME}.service"

echo "已安装并启动 systemd 用户服务 ${SERVICE_NAME}。"
echo "  服务地址：http://localhost:${PORT}"
echo "  查看状态：systemctl --user status ${SERVICE_NAME}"
echo "  查看日志：journalctl --user -u ${SERVICE_NAME} -f"
echo "  移除服务：./scripts/install-service.sh --remove"

LINGER="$(loginctl show-user "$USER" -p Linger 2>/dev/null | cut -d= -f2 || true)"
if [[ "$LINGER" != "yes" ]]; then
  echo ""
  echo "提示：当前用户未开启 linger，服务只会在你登录后启动。"
  echo "      如需开机（未登录）自启，请执行一次：sudo loginctl enable-linger ${USER}"
fi
