param(
    [string]$DataDir = "data",
    [string]$OutDir = "backups"
)

# 备份：把 data/（SQLite + 上传图片）与 .env 打包成 zip。
# 建议在停止服务后执行，或至少确认没有正在生成的周卷。

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

if (-not (Test-Path $DataDir)) {
    Write-Error "找不到数据目录：$DataDir"
    exit 1
}
New-Item -ItemType Directory -Force $OutDir | Out-Null

$stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$zip = Join-Path $OutDir "mistake-tutor-$stamp.zip"
$items = @($DataDir)
if (Test-Path ".env") { $items += ".env" }

Compress-Archive -Path $items -DestinationPath $zip -Force
Write-Host "已备份到 $zip"
Write-Host "恢复方法：停止服务 → 用备份中的 data/ 覆盖仓库的 data/ → 重启。"
