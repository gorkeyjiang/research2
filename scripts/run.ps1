param(
    [int]$Port = 8000,
    [string]$HostAddress = "0.0.0.0",
    [switch]$SkipBuild,
    [switch]$BuildOnly,
    [switch]$Reload
)

# 一键启动（Windows）。这里只负责找到 Python，真正的启动逻辑在跨平台的 scripts\run.py 里。
# 用法：powershell -ExecutionPolicy Bypass -File scripts\run.ps1 [-Port 8000] [-SkipBuild] [-BuildOnly] [-Reload]

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$launcher = Join-Path $PSScriptRoot "run.py"

if (-not (Test-Path $launcher)) {
    Write-Host "找不到启动器：$launcher" -ForegroundColor Red
    exit 1
}

# 依次尝试：项目内 .venv → python → py -3
$venvPython = Join-Path $root ".venv\Scripts\python.exe"
$pythonExe = $null
$pythonPrefix = @()

if (Test-Path $venvPython) {
    $pythonExe = $venvPython
} else {
    $cmd = Get-Command "python" -ErrorAction SilentlyContinue
    if (-not $cmd) { $cmd = Get-Command "py" -ErrorAction SilentlyContinue; if ($cmd) { $pythonPrefix = @("-3") } }
    if ($cmd) { $pythonExe = $cmd.Source }
}

if (-not $pythonExe) {
    Write-Host "未找到 Python：请到 https://www.python.org 安装 Python 3.11 或更高版本后重试。" -ForegroundColor Yellow
    exit 1
}

$argsList = @($launcher, "--host", $HostAddress, "--port", "$Port")
if ($SkipBuild) { $argsList += "--skip-build" }
if ($BuildOnly) { $argsList += "--build-only" }
if ($Reload) { $argsList += "--reload" }

& $pythonExe @pythonPrefix @argsList
exit $LASTEXITCODE
