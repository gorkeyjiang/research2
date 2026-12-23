param(
    [switch]$Remove,
    [int]$Port = 8000
)

# 用 Windows 计划任务让后端在登录后自动启动（无需管理员权限）。
# 如已安装 NSSM，也可改为：nssm install MistakeTutor "powershell.exe" "-NoProfile -ExecutionPolicy Bypass -File <path>\scripts\run.ps1 -SkipBuild -Port 8000"

$taskName = "MistakeTutor"
$runScript = Join-Path $PSScriptRoot "run.ps1"

if ($Remove) {
    Unregister-ScheduledTask -TaskName $taskName -Confirm:$false -ErrorAction SilentlyContinue
    Write-Host "已移除计划任务 $taskName"
    exit 0
}

$action = New-ScheduledTaskAction `
    -Execute "powershell.exe" `
    -Argument "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$runScript`" -Port $Port -SkipBuild"
$trigger = New-ScheduledTaskTrigger -AtLogOn
$settings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -RestartCount 3 `
    -RestartInterval (New-TimeSpan -Minutes 1) `
    -ExecutionTimeLimit ([TimeSpan]::Zero)

Register-ScheduledTask `
    -TaskName $taskName `
    -Action $action `
    -Trigger $trigger `
    -Settings $settings `
    -Description "错题学习助手后端（登录后自动启动）" `
    -Force | Out-Null

Start-ScheduledTask -TaskName $taskName
Write-Host "已注册计划任务 $taskName：登录 Windows 后自动启动后端（隐藏窗口）。"
Write-Host "服务地址：http://localhost:$Port"
Write-Host "移除：powershell -ExecutionPolicy Bypass -File scripts\install-service.ps1 -Remove"
