<#
Crée (ou met à jour) la tâche Windows qui lance la synchro Splinter.

Déclencheurs :
- à l'ouverture de session (après un démarrage du PC) ;
- à chaque sortie de veille (le PC rallumé par l'utilisateur, ou par le minuteur avec -Reveil) ;
- chaque soir à l'heure choisie, si le PC est allumé à ce moment-là.
Par défaut la tâche NE réveille PAS le PC : les données sont mises à jour dès qu'il est utilisé.
Avec -Reveil, le déclencheur du soir sort le PC de veille (s'il est en veille à cette heure-là).

La synchro est ignorée si la dernière réussie date de moins de -IntervalleMin heures, pour ne pas
resynchroniser à chaque réveil ou ouverture de session dans la journée. Sans fenêtre, dans la
session de l'utilisateur ; journal dans Data\logs\sync.log.

Usage :  powershell -ExecutionPolicy Bypass -File scripts\planifier_synchro.ps1 [-Heure 22:00] [-IntervalleMin 6] [-Reveil]
Suppression :  Unregister-ScheduledTask -TaskName "Splinter - synchro Garmin"
#>
param(
    [string]$Heure = "22:00",
    [double]$IntervalleMin = 6,
    [switch]$Reveil
)

$ErrorActionPreference = "Stop"
$repo = Split-Path -Parent $PSScriptRoot
$pythonw = Join-Path $repo ".venv\Scripts\pythonw.exe"
if (-not (Test-Path $pythonw)) { throw "Environnement Python introuvable : $pythonw" }

$taskName = "Splinter - synchro Garmin"
$user = "$env:USERDOMAIN\$env:USERNAME"
$arg = "-m splinter.nightly --if-older-than " + $IntervalleMin.ToString([Globalization.CultureInfo]::InvariantCulture)
$action = New-ScheduledTaskAction -Execute $pythonw -Argument $arg -WorkingDirectory $repo

$daily = New-ScheduledTaskTrigger -Daily -At $Heure
$logon = New-ScheduledTaskTrigger -AtLogOn -User $user

# sortie de veille : événement 1 de Power-Troubleshooter dans le journal Système
$eventClass = Get-CimClass -ClassName MSFT_TaskEventTrigger -Namespace Root/Microsoft/Windows/TaskScheduler
$wake = $eventClass | New-CimInstance -ClientOnly
$wake.Enabled = $true
$wake.Subscription = @"
<QueryList><Query Id="0" Path="System"><Select Path="System">*[System[Provider[@Name='Microsoft-Windows-Power-Troubleshooter'] and EventID=1]]</Select></Query></QueryList>
"@

$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit (New-TimeSpan -Hours 1) -MultipleInstances IgnoreNew
$settings.WakeToRun = [bool]$Reveil
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited

Register-ScheduledTask -TaskName $taskName -Action $action -Trigger @($daily, $wake, $logon) -Settings $settings `
    -Principal $principal -Description "Synchronise Garmin Connect et régénère l'export Splinter pour Claude." -Force | Out-Null

Get-ScheduledTask -TaskName $taskName | Get-ScheduledTaskInfo | Select-Object TaskName, NextRunTime
