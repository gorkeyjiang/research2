param(
    [string]$Password = "",
    [switch]$Disable
)

# 开启 / 关闭公网访问保护（只改 .env 里的 PUBLIC_ACCESS / ACCESS_PASSWORD，其它行原样保留）。
#   powershell -ExecutionPolicy Bypass -File scripts\enable-public.ps1                       # 自动生成 10 位密码
#   powershell -ExecutionPolicy Bypass -File scripts\enable-public.ps1 -Password "my-secret" # 指定密码（至少 6 位）
#   powershell -ExecutionPolicy Bypass -File scripts\enable-public.ps1 -Disable              # 关闭保护
# 对应 Ubuntu 的 scripts/enable-public.sh。

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$envPath = Join-Path $root ".env"
$examplePath = Join-Path $root ".env.example"
$alphabet = "abcdefghjkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789"

function New-AccessPassword {
    $bytes = New-Object byte[] 16
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    $rng.GetBytes($bytes)
    $rng.Dispose()
    $chars = @()
    for ($i = 0; $i -lt 10; $i++) {
        $chars += $alphabet[$bytes[$i] % $alphabet.Length]
    }
    return ($chars -join "")
}

if (-not (Test-Path $envPath)) {
    if (Test-Path $examplePath) {
        Copy-Item $examplePath $envPath
    } else {
        New-Item -ItemType File -Path $envPath | Out-Null
    }
}

$text = [System.IO.File]::ReadAllText($envPath)
$newline = if ($text.Contains("`r`n")) { "`r`n" } else { "`n" }
$lines = New-Object System.Collections.Generic.List[string]
if ($text.Length -gt 0) {
    foreach ($line in ($text -split "`r?`n")) { $lines.Add($line) }
    while ($lines.Count -gt 0 -and $lines[$lines.Count - 1] -eq "") { $lines.RemoveAt($lines.Count - 1) }
}

function Set-EnvLine([string]$key, [string]$value) {
    $pattern = "^\s*" + [regex]::Escape($key) + "\s*="
    for ($i = 0; $i -lt $lines.Count; $i++) {
        if ($lines[$i] -match $pattern) {
            $lines[$i] = "$key=$value"
            return
        }
    }
    $lines.Add("$key=$value")
}

# 告诉用户「怎么重启」：注册过计划任务就直接重启任务，否则给出手动办法
function Show-RestartHint {
    $hasTask = $false
    try { $hasTask = [bool](Get-ScheduledTask -TaskName "MistakeTutor" -ErrorAction SilentlyContinue) } catch { $hasTask = $false }
    if ($hasTask) {
        Write-Host "重启后端使配置生效：Stop-ScheduledTask -TaskName MistakeTutor; Start-ScheduledTask -TaskName MistakeTutor" -ForegroundColor Yellow
    } else {
        Write-Host "重启后端使配置生效（还没注册计划任务；想登录后自动启动就先运行 scripts\install-service.ps1）：" -ForegroundColor Yellow
        Write-Host "  · 在终端前台跑的（scripts\run.ps1）：回到那个窗口按 Ctrl+C，再重新运行 scripts\run.ps1 -SkipBuild"
        Write-Host "  · 后台跑的：任务管理器结束对应的 python 进程后重新运行（用 NSSM 装的则 nssm restart MistakeTutor）"
    }
}

if ($Disable) {
    Set-EnvLine "PUBLIC_ACCESS" "false"
    [System.IO.File]::WriteAllText($envPath, (($lines -join $newline) + $newline), (New-Object System.Text.UTF8Encoding($false)))
    Write-Host "已关闭公网访问保护（PUBLIC_ACCESS=false）。" -ForegroundColor Green
    Show-RestartHint
    Write-Host "注意：如果仍在运行 Cloudflare Tunnel / Tailscale Funnel / 端口映射，请一并停掉，否则服务会重新暴露在公网上。"
    exit 0
}

if ($Password -ne "") {
    if ($Password.Length -lt 6) {
        Write-Host "密码太短：请至少 6 位（建议 8 位以上，含字母和数字）。" -ForegroundColor Yellow
        exit 1
    }
    $effective = $Password
    $generated = $false
} else {
    $effective = New-AccessPassword
    $generated = $true
}

Set-EnvLine "PUBLIC_ACCESS" "true"
Set-EnvLine "ACCESS_PASSWORD" $effective
# UTF-8 无 BOM 写回，保持原有换行风格（python-dotenv / pydantic-settings 均可读取）
[System.IO.File]::WriteAllText($envPath, (($lines -join $newline) + $newline), (New-Object System.Text.UTF8Encoding($false)))

Write-Host "已开启公网访问保护（PUBLIC_ACCESS=true），密码已写入 .env 的 ACCESS_PASSWORD。" -ForegroundColor Green
if ($generated) {
    Write-Host "  自动生成的访问密码：$effective" -ForegroundColor Cyan
} else {
    Write-Host "  访问密码：$effective（你自己指定的）" -ForegroundColor Cyan
}
Show-RestartHint
Write-Host "生效后按 README「公网访问」三选一配置隧道 / 反向代理："
Write-Host "  Cloudflare Tunnel（推荐，免开端口） / Tailscale Funnel / Caddy + 端口映射"
Write-Host "提示：每台设备登录一次即可，默认 30 天免登录（SESSION_TTL_DAYS）。"
