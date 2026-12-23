param(
    [int]$Port = 8000,
    [switch]$Remove
)

# 允许同一局域网内的平板 / 手机访问本机后端端口（默认 8000）。
# 必须以【管理员身份】运行 PowerShell 后执行：
#   powershell -ExecutionPolicy Bypass -File scripts\allow-lan.ps1
# 移除规则：
#   powershell -ExecutionPolicy Bypass -File scripts\allow-lan.ps1 -Remove

$ruleName = "MistakeTutor TCP $Port"
$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)

if (-not $isAdmin) {
    Write-Host "需要管理员权限：请右键「终端 / Windows PowerShell」→「以管理员身份运行」，再执行本脚本。" -ForegroundColor Yellow
    exit 1
}

Get-NetFirewallRule -DisplayName $ruleName -ErrorAction SilentlyContinue | Remove-NetFirewallRule -ErrorAction SilentlyContinue

if ($Remove) {
    Write-Host "已移除防火墙规则：$ruleName"
    exit 0
}

New-NetFirewallRule `
    -DisplayName $ruleName `
    -Direction Inbound `
    -Action Allow `
    -Protocol TCP `
    -LocalPort $Port `
    -Profile Private `
    -RemoteAddress LocalSubnet `
    -Description "错题学习助手：允许同一局域网设备访问后端端口" | Out-Null

Write-Host "已添加防火墙规则：$ruleName（仅专用网络、仅本网段，其他网络不放行）" -ForegroundColor Green

$ips = @()
try {
    $upIf = (Get-NetAdapter -ErrorAction Stop | Where-Object { $_.Status -eq 'Up' }).Name
    $ips = Get-NetIPAddress -AddressFamily IPv4 -ErrorAction Stop |
        Where-Object { $upIf -contains $_.InterfaceAlias -and $_.IPAddress -notlike '127.*' -and $_.IPAddress -notlike '169.254.*' } |
        Select-Object -ExpandProperty IPAddress -Unique
} catch { }
foreach ($ip in $ips) {
    Write-Host "  平板 / 手机访问：http://${ip}:$Port"
}
