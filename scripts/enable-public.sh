#!/usr/bin/env bash
# 开启 / 关闭公网访问保护（只改 .env 里的 PUBLIC_ACCESS / ACCESS_PASSWORD，其它行原样保留）。
#   ./scripts/enable-public.sh                       # 自动生成 10 位访问密码
#   ./scripts/enable-public.sh --password my-secret  # 指定密码（至少 6 位）
#   ./scripts/enable-public.sh --disable             # 关闭保护
# 对应 Windows 的 scripts/enable-public.ps1。
set -euo pipefail

PASSWORD=""
DISABLE=false

while [[ $# -gt 0 ]]; do
  case "$1" in
    --password|-p) PASSWORD="${2:?缺少密码}"; shift 2 ;;
    --disable) DISABLE=true; shift ;;
    -h|--help) echo "用法: $0 [--password 密码] [--disable]"; exit 0 ;;
    *) echo "未知参数: $1" >&2; exit 1 ;;
  esac
done

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="$ROOT/.env"
EXAMPLE_FILE="$ROOT/.env.example"

if [[ ! -f "$ENV_FILE" ]]; then
  if [[ -f "$EXAMPLE_FILE" ]]; then
    cp "$EXAMPLE_FILE" "$ENV_FILE"
  else
    : > "$ENV_FILE"
  fi
fi

# 原地替换 KEY=value 行（没有就追加），保持其余内容与文件权限不变
set_env_line() {
  local key="$1" value="$2" tmp found=0 line
  tmp="$(mktemp)"
  while IFS= read -r line || [[ -n "$line" ]]; do
    if [[ "$line" =~ ^[[:space:]]*${key}[[:space:]]*= ]]; then
      printf '%s=%s\n' "$key" "$value" >> "$tmp"
      found=1
    else
      printf '%s\n' "$line" >> "$tmp"
    fi
  done < "$ENV_FILE"
  if [[ "$found" -eq 0 ]]; then
    printf '%s=%s\n' "$key" "$value" >> "$tmp"
  fi
  cat "$tmp" > "$ENV_FILE"
  rm -f "$tmp"
}

if [[ "$DISABLE" == "true" ]]; then
  set_env_line PUBLIC_ACCESS false
  echo "已关闭公网访问保护（PUBLIC_ACCESS=false），重启服务后生效。"
  echo "注意：如果仍在运行 Cloudflare Tunnel / Tailscale Funnel / 端口映射，请一并停掉，否则服务会重新暴露在公网上。"
  exit 0
fi

if [[ -n "$PASSWORD" ]]; then
  if [[ "${#PASSWORD}" -lt 6 ]]; then
    echo "密码太短：请至少 6 位（建议 8 位以上，含字母和数字）。" >&2
    exit 1
  fi
  GENERATED=false
else
  PASSWORD="$(python3 -c 'import secrets; a="abcdefghjkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789"; print("".join(secrets.choice(a) for _ in range(10)))' 2>/dev/null || true)"
  if [[ -z "$PASSWORD" ]]; then
    PASSWORD="$(LC_ALL=C tr -dc 'abcdefghjkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789' < /dev/urandom | head -c 10 || true)"
  fi
  GENERATED=true
fi

set_env_line PUBLIC_ACCESS true
set_env_line ACCESS_PASSWORD "$PASSWORD"

echo "已开启公网访问保护（PUBLIC_ACCESS=true），密码已写入 .env 的 ACCESS_PASSWORD。"
if [[ "$GENERATED" == "true" ]]; then
  echo "  自动生成的访问密码：$PASSWORD"
else
  echo "  访问密码：$PASSWORD（你自己指定的）"
fi
echo "请重启后端服务生效，然后按 README「公网访问」三选一配置隧道 / 反向代理："
echo "  Cloudflare Tunnel（推荐，免开端口） / Tailscale Funnel / Caddy + 端口映射"
echo "提示：每台设备登录一次即可，默认 30 天免登录（SESSION_TTL_DAYS）。"
