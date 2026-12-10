<#
Start the live dashboards automatically whenever you sign in to Windows.

    powershell -ExecutionPolicy Bypass -File install_live_autostart.ps1 -Config "D:\...\live-dashboard\live-clients.json"
    powershell -ExecutionPolicy Bypass -File install_live_autostart.ps1 -Remove      # undo

It registers one Task Scheduler task, "Brand Dashboards (live)", that runs live_server.py in the background with no window.
Nothing else on the machine is changed. Stop it any time with:  Stop-ScheduledTask "Brand Dashboards (live)"
#>
param(
    [string]$Config,
    [switch]$Remove
)
$name = "Brand Dashboards (live)"
if ($Remove) {
    Unregister-ScheduledTask -TaskName $name -Confirm:$false -ErrorAction SilentlyContinue
    Write-Host "Removed '$name'."
    return
}
if (-not $Config -or -not (Test-Path $Config)) { throw "Pass -Config <path to live-clients.json>." }
$py = (Get-Command pythonw.exe -ErrorAction SilentlyContinue).Source
if (-not $py) { $py = (Get-Command python.exe).Source }
$script = Join-Path $PSScriptRoot "live_server.py"
$action = New-ScheduledTaskAction -Execute $py -Argument "`"$script`" --config `"$((Resolve-Path $Config).Path)`""
$trigger = New-ScheduledTaskTrigger -AtLogOn
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1)
Register-ScheduledTask -TaskName $name -Action $action -Trigger $trigger -Settings $settings -Description "Keeps the client live dashboards current (sync every few minutes, served on 127.0.0.1)." -Force | Out-Null
Start-ScheduledTask -TaskName $name
Write-Host "Installed and started '$name'. Open http://127.0.0.1:8765/ (the sync log is next to live-clients.json)."
