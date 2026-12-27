<#
.SYNOPSIS
    一键注册 Windows 任务计划程序，使 R9000P 温度推送脚本开机静默后台运行（无黑框）。
.EXAMPLE
    powershell -ExecutionPolicy Bypass -File .\install_autostart.ps1
#>

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$AgentPy   = Join-Path $ScriptDir "r9000p_temp_agent.py"
$CfgPath   = Join-Path $ScriptDir "config.json"

if (-not (Test-Path $CfgPath)) {
    Copy-Item (Join-Path $ScriptDir "config.example.json") $CfgPath
    Write-Host "[Info] 已从模板创建 config.json，请确认 cooler_url 后重新运行（默认 http://legion-cooler.local/api/temp）。" -ForegroundColor Yellow
}

$PythonW = (Get-Command pythonw.exe -ErrorAction SilentlyContinue).Source
if (-not $PythonW) {
    $PythonW = (Get-Command python.exe -ErrorAction Stop).Source
}

$TaskName = "LegionR9000PCoolerTempAgent"
$Action   = New-ScheduledTaskAction -Execute $PythonW -Argument "`"$AgentPy`" --config `"$CfgPath`"" -WorkingDirectory $ScriptDir
$Trigger  = New-ScheduledTaskTrigger -AtLogOn
$Settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1)

Register-ScheduledTask -TaskName $TaskName -Action $Action -Trigger $Trigger -Settings $Settings -Force | Out-Null
Start-ScheduledTask -TaskName $TaskName
Write-Host "[OK] 已注册并启动开机后台任务：$TaskName ($PythonW)" -ForegroundColor Green
