$ErrorActionPreference = 'Stop'; $L = 'C:\lab'; New-Item -ItemType Directory $L -Force | Out-Null
"### $((Get-CimInstance Win32_OperatingSystem).Caption) PS $($PSVersionTable.PSVersion) pwsh $(& pwsh -NoProfile -Command '$PSVersionTable.PSVersion.ToString()')"
Set-Content "$L\old.ps1" "Get-WmiObject Win32_OperatingSystem | Select-Object -ExpandProperty Caption | Out-File C:\lab\old.txt`nGet-EventLog -LogName System -Newest 1 | Out-Null"
Set-Content "$L\new.ps1" "Get-CimInstance Win32_OperatingSystem | Select-Object -ExpandProperty Caption | Out-File C:\lab\new.txt"
$p = New-ScheduledTaskPrincipal -UserId SYSTEM -LogonType ServiceAccount -RunLevel Highest
$act = { param($exe, $arg) New-ScheduledTaskAction -Execute $exe -Argument $arg }
Register-ScheduledTask LabOld -Principal $p -Action (& $act 'powershell.exe' '-NoProfile -File "C:\lab\old.ps1"') | Out-Null
Register-ScheduledTask LabNew -Principal $p -Action (& $act 'powershell.exe' '-NoProfile -ExecutionPolicy Bypass -File C:\lab\new.ps1') | Out-Null
Register-ScheduledTask LabInline -Principal $p -Action (& $act 'C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe' '-Command "Get-Date"') | Out-Null
$r = & "$PSScriptRoot\task-audit.ps1"; $r | Format-List | Out-String
$o = $r | Where-Object Task -eq '\LabOld'; if ($o.NotIn7 -notmatch '1: Get-WmiObject; 2: Get-EventLog') { throw 'audit old' }
if (($r | Where-Object Task -eq '\LabNew').NotIn7 -ne '') { throw 'audit new' }; if (($r | Where-Object Task -eq '\LabInline').NotIn7 -notlike 'Inline*') { throw 'audit inline' }
function Run($t) { Start-ScheduledTask $t; Start-Sleep 12; while ((Get-ScheduledTask $t).State -eq 'Running') { Start-Sleep 2 }; '{0}: result {1}' -f $t, (Get-ScheduledTaskInfo $t).LastTaskResult }
Run LabOld; Run LabNew; "old.txt first bytes: $((Get-Content $L\old.txt -Encoding Byte -TotalCount 4) -join ' ')"
$pwsh = (Get-Command pwsh).Source; "pwsh at $pwsh"
foreach ($t in 'LabOld', 'LabNew') { $f = if ($t -eq 'LabOld') { 'old' } else { 'new' }; Set-ScheduledTask $t -Action (New-ScheduledTaskAction -Execute $pwsh -Argument "-NoProfile -File C:\lab\$f.ps1") | Out-Null }
Remove-Item $L\*.txt; Run LabOld; "old.txt after pwsh: exists $(Test-Path $L\old.txt), $((Get-Item $L\old.txt -ErrorAction SilentlyContinue).Length) bytes"; Run LabNew; "new.txt first bytes: $((Get-Content $L\new.txt -Encoding Byte -TotalCount 4) -join ' ')"
Set-Content "$L\stop.ps1" "`$ErrorActionPreference = 'Stop'`nGet-WmiObject Win32_OperatingSystem"; Set-ScheduledTask LabOld -Action (New-ScheduledTaskAction -Execute $pwsh -Argument '-NoProfile -File C:\lab\stop.ps1') | Out-Null; Run LabOld
"Execution policy pwsh: $(& pwsh -NoProfile -Command 'Get-ExecutionPolicy -Scope LocalMachine') / 5.1: $(Get-ExecutionPolicy -Scope LocalMachine)"
"5.1 modules through compatibility: "; & pwsh -NoProfile -Command 'Import-Module ServerManager -WarningAction SilentlyContinue; (Get-Module ServerManager).ModuleType; (Get-Command Get-WindowsFeature).CommandType; Get-Module -ListAvailable ScheduledTasks | Select-Object -First 1 -ExpandProperty Path'
"exit codes, called directly:"; foreach ($f in 'old', 'stop') { & $pwsh -NoProfile -File "$L\$f.ps1" *> $null; "pwsh $f.ps1 -> $LASTEXITCODE"; powershell -NoProfile -File "$L\$f.ps1" *> $null; "powershell $f.ps1 -> $LASTEXITCODE" }
"old.txt after pwsh: $((Get-Item $L\old.txt -ErrorAction SilentlyContinue).Length) bytes"
