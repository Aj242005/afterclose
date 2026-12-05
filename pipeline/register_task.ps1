# Register the local research runner for 17:00 machine time (must be India Standard Time).
$workspace = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$python = (Resolve-Path -LiteralPath (Join-Path $workspace '.venv\Scripts\python.exe')).Path
if ((Get-TimeZone).Id -ne 'India Standard Time') {
    throw 'Set the Windows time zone to India Standard Time or adjust the scheduled trigger.'
}
$action = New-ScheduledTaskAction -Execute $python -Argument 'pipeline\auto_daily.py' -WorkingDirectory $workspace
$trigger = New-ScheduledTaskTrigger -Daily -At '17:00'
$trigger.Repetition = New-CimInstance -Namespace 'Root/Microsoft/Windows/TaskScheduler' `
    -ClassName 'MSFT_TaskRepetitionPattern' -ClientOnly `
    -Property @{ Interval = 'PT1H'; Duration = 'PT6H'; StopAtDurationEnd = $false }
$settings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Hours 2)
Register-ScheduledTask -TaskName 'AftercloseResearchDaily' -Action $action -Trigger $trigger -Settings $settings `
    -Description 'Issue local experimental NSE forecasts after the market closes' -Force | Out-Null
Write-Host 'AftercloseResearchDaily registered hourly from 17:00 through 22:00 IST. View status in Task Scheduler.'
