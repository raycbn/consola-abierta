# Which retired cmdlets still answer in PowerShell 7 on a real server, and how.
$pwsh = (Get-Command pwsh).Source; "### $((Get-CimInstance Win32_OperatingSystem).Caption) pwsh $(& $pwsh -NoProfile -Command '$PSVersionTable.PSVersion.ToString()')"
Set-Content C:\probe.ps1 @'
foreach ($c in 'Get-WmiObject','Invoke-WmiMethod','Get-EventLog','Write-EventLog','New-WebServiceProxy','Register-ScheduledJob','Add-PSSnapin','Get-DscConfiguration','Get-CimInstance','Send-MailMessage') {
  $x = Get-Command $c -ErrorAction SilentlyContinue; "{0,-24} {1}" -f $c, $(if ($x) { "$($x.CommandType) from $($x.Source)" } else { 'not found' })
}
try { "Get-WmiObject: $((Get-WmiObject Win32_OperatingSystem -ErrorAction Stop).GetType().FullName)" } catch { "Get-WmiObject fails: $($_.Exception.Message)" }
try { $m = (Get-WmiObject Win32_Process -Filter "Name='pwsh.exe'" | Select-Object -First 1); "method on result: $([bool]($m.PSObject.Methods.Name -contains 'GetOwner'))" } catch { "method: $($_.Exception.Message)" }
"sessions: $((Get-PSSession | ForEach-Object Name) -join ',')"; "modules: $((Get-Module | ForEach-Object { "$($_.Name)($($_.ModuleType))" }) -join ', ')"
"policy key: $((Get-Content "$PSHOME/powershell.config.json" -ErrorAction SilentlyContinue) -join ' ')"; "module path: $env:PSModulePath"
try { workflow x { Get-Date } } catch { "workflow: $($_.FullyQualifiedErrorId)" }
'@
(Get-Content C:\probe.ps1 | Where-Object { $_ -notmatch '^try \{ workflow' }) | Set-Content C:\probe2.ps1
"-- from this shell (inherits its module path)"; & $pwsh -NoProfile -File C:\probe2.ps1
"-- as a scheduled task"; Register-ScheduledTask Probe -Principal (New-ScheduledTaskPrincipal -UserId SYSTEM -LogonType ServiceAccount -RunLevel Highest) -Action (New-ScheduledTaskAction -Execute cmd.exe -Argument "/c `"`"$pwsh`" -NoProfile -File C:\probe2.ps1 > C:\probe.txt 2>&1`"") | Out-Null
Start-ScheduledTask Probe; Start-Sleep 25; Get-Content C:\probe.txt
"-- failures and exit codes"
$ErrorActionPreference = 'SilentlyContinue'; $cases = [ordered]@{ missing = 'Get-NotHere'; missingStop = "`$ErrorActionPreference='Stop'; Get-NotHere"; throwing = 'throw "x"'; nonTerminating = 'Get-Item C:\nope'; exit3 = 'exit 3' }
foreach ($k in $cases.Keys) { Set-Content C:\case.ps1 $cases[$k]; $r = foreach ($e in 'powershell', $pwsh) { & $e -NoProfile -ExecutionPolicy Bypass -File C:\case.ps1 2>&1 | Out-Null; $LASTEXITCODE }; "{0,-16} 5.1={1} 7={2}" -f $k, $r[0], $r[1] }
exit 0
