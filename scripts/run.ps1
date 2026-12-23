param(
    [int]$Port = 8000,
    [string]$HostAddress = "0.0.0.0",
    [switch]$SkipBuild,
    [switch]$Reload
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "已从 .env.example 创建 .env，请填写 OPENAI_API_KEY 等配置后重启。"
}

# 1) Python 虚拟环境
$venvPython = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $venvPython)) {
    Write-Host "创建虚拟环境 .venv 并安装依赖 ..."
    python -m venv .venv
    & $venvPython -m pip install --upgrade pip --quiet
    & $venvPython -m pip install -e . --quiet
    if ($LASTEXITCODE -ne 0) { throw "依赖安装失败，请检查网络或 pip 源" }
}

# 2) 前端构建产物（缺失或源码更新时自动重新构建）
if (-not $SkipBuild) {
    $distIndex = Join-Path $root "frontend\dist\index.html"
    $frontendSrc = Join-Path $root "frontend\src"
    $needsBuild = -not (Test-Path $distIndex)
    if (-not $needsBuild -and (Test-Path $frontendSrc)) {
        $latestSrc = Get-ChildItem $frontendSrc -Recurse -File | Sort-Object LastWriteTime -Descending | Select-Object -First 1
        if ($latestSrc -and $latestSrc.LastWriteTime -gt (Get-Item $distIndex).LastWriteTime) { $needsBuild = $true }
    }
    if ($needsBuild) {
        Write-Host "构建前端 ..."
        Push-Location frontend
        try {
            $oldPref = $ErrorActionPreference
            $ErrorActionPreference = "Continue"
            if (-not (Test-Path "node_modules")) {
                & cmd /c "npm.cmd install --no-audit --no-fund"
            }
            & cmd /c "npm.cmd run build"
            $buildExit = $LASTEXITCODE
            $ErrorActionPreference = $oldPref
            if ($buildExit -ne 0) { throw "前端构建失败（exit=$buildExit）" }
        } finally {
            Pop-Location
        }
    }
}

# 3) 启动后端（FastAPI 同时托管前端静态文件）
$env:PYTHONPATH = Join-Path $root "src"
$serverArgs = @("-m", "research_agent.server", "--host", $HostAddress, "--port", "$Port")
if ($Reload) { $serverArgs += "--reload" }

# 探测本机局域网 IP（只取在线网卡），用于打印平板/手机可访问的地址
$lanIps = @()
try {
    $upIf = (Get-NetAdapter -ErrorAction Stop | Where-Object { $_.Status -eq 'Up' }).Name
    $lanIps = @(Get-NetIPAddress -AddressFamily IPv4 -ErrorAction Stop |
        Where-Object { $upIf -contains $_.InterfaceAlias -and $_.IPAddress -notlike '127.*' -and $_.IPAddress -notlike '169.254.*' } |
        Select-Object -ExpandProperty IPAddress -Unique)
} catch { }
if ($lanIps.Count -eq 0) {
    try {
        $lanIps = @((ipconfig) | Select-String -Pattern 'IPv4' | ForEach-Object { ($_ -split ':')[-1].Trim() } |
            Where-Object { $_ -match '^\d+\.\d+\.\d+\.\d+$' } | Select-Object -Unique)
    } catch { }
}

Write-Host ""
Write-Host "错题学习助手已启动："
Write-Host "  本机访问     http://localhost:$Port"
if ($lanIps.Count -gt 0) {
    foreach ($ip in $lanIps) {
        Write-Host "  平板/手机    http://${ip}:$Port   （需连同一个 Wi-Fi / 局域网）"
    }
} else {
    Write-Host "  平板/手机    http://<本机局域网IP>:$Port   （用 ipconfig 查看本机 IPv4）"
}
Write-Host "  接口文档     http://localhost:$Port/docs"

# 检查防火墙是否已放行该端口（只提示，不阻塞启动）
$ruleName = "MistakeTutor TCP $Port"
$ruleOk = $false
try {
    $ruleOk = [bool](Get-NetFirewallRule -DisplayName $ruleName -ErrorAction SilentlyContinue |
        Where-Object { $_.Direction -eq 'Inbound' -and $_.Action -eq 'Allow' -and "$($_.Enabled)" -eq 'True' })
} catch { }
if (-not $ruleOk) {
    Write-Host ""
    Write-Host "  提示：如果平板/手机打不开页面，多半是 Windows 防火墙拦截。" -ForegroundColor Yellow
    Write-Host "        请用【管理员】终端运行一次：powershell -ExecutionPolicy Bypass -File scripts\allow-lan.ps1" -ForegroundColor Yellow
}
Write-Host ""
& $venvPython @serverArgs
