#!/usr/bin/env bash
# 备份：把 data/（SQLite + 上传图片）与 .env 打包成 tar.gz。对应 Windows 的 scripts/backup.ps1。
# 建议在停止服务后执行，或至少确认没有正在生成的周卷。
#   ./scripts/backup.sh [--data data] [--out backups]
set -euo pipefail

DATA_DIR="data"
OUT_DIR="backups"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --data) DATA_DIR="${2:?缺少数据目录}"; shift 2 ;;
    --out) OUT_DIR="${2:?缺少输出目录}"; shift 2 ;;
    -h|--help) echo "用法: $0 [--data data] [--out backups]"; exit 0 ;;
    *) echo "未知参数: $1" >&2; exit 1 ;;
  esac
done

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

if [[ ! -d "$DATA_DIR" ]]; then
  echo "找不到数据目录：$DATA_DIR" >&2
  exit 1
fi
mkdir -p "$OUT_DIR"

STAMP="$(date +%Y%m%d-%H%M%S)"
ARCHIVE="$OUT_DIR/mistake-tutor-${STAMP}.tar.gz"
ITEMS=("$DATA_DIR")
if [[ -f ".env" ]]; then
  ITEMS+=(".env")
fi

tar -czf "$ARCHIVE" "${ITEMS[@]}"
echo "已备份到 $ARCHIVE"
echo "恢复方法：停止服务 → tar -xzf $ARCHIVE → 重启。"
