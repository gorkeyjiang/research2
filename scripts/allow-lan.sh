#!/usr/bin/env bash
# 允许局域网 / 公网访问本机后端端口（Linux）。对应 Windows 的 scripts/allow-lan.ps1。
#   ./scripts/allow-lan.sh                # 放行端口（默认 8000）
#   ./scripts/allow-lan.sh --port 8080    # 指定端口
#   ./scripts/allow-lan.sh --remove       # 移除规则
set -euo pipefail

PORT=8000
REMOVE=false

while [[ $# -gt 0 ]]; do
  case "$1" in
    --port|-p) PORT="${2:?缺少端口号}"; shift 2 ;;
    --remove) REMOVE=true; shift ;;
    -h|--help) echo "用法: $0 [--port 8000] [--remove]"; exit 0 ;;
    *) echo "未知参数: $1" >&2; exit 1 ;;
  esac
done

if command -v ufw >/dev/null 2>&1; then
  if [[ "$REMOVE" == "true" ]]; then
    sudo ufw delete allow "${PORT}/tcp"
    echo "已移除 ufw 规则：${PORT}/tcp"
  else
    sudo ufw allow "${PORT}/tcp"
    echo "已放行 ufw 入站：${PORT}/tcp"
  fi
elif command -v firewall-cmd >/dev/null 2>&1; then
  if [[ "$REMOVE" == "true" ]]; then
    sudo firewall-cmd --permanent --remove-port="${PORT}/tcp" >/dev/null
    echo "已移除 firewalld 规则：${PORT}/tcp"
  else
    sudo firewall-cmd --permanent --add-port="${PORT}/tcp" >/dev/null
    echo "已放行 firewalld 入站：${PORT}/tcp"
  fi
  sudo firewall-cmd --reload >/dev/null
else
  echo "未检测到 ufw / firewalld：多数云主机或 NAT 后的内网机器默认已放行。"
  echo "如果外网仍访问不了，请检查云安全组 / 路由器端口映射，或改用 Cloudflare Tunnel / Tailscale（见 README「公网访问」）。"
fi

IP_LIST="$(hostname -I 2>/dev/null || true)"
if [[ -z "${IP_LIST// /}" ]]; then
  IP_LIST="$(ip -4 -o addr show scope global 2>/dev/null | awk '{print $4}' | cut -d/ -f1 | tr '\n' ' ' || true)"
fi

if [[ -n "${IP_LIST// /}" ]]; then
  for ip in $IP_LIST; do
    [[ -z "$ip" || "$ip" == *:* ]] && continue
    echo "  局域网访问：http://${ip}:${PORT}"
  done
else
  echo "  用 ip -4 addr 查看本机 IP 后访问：http://<本机IP>:${PORT}"
fi
