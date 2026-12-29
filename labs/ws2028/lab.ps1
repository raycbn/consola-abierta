$ErrorActionPreference = 'Stop'
$os = Get-CimInstance Win32_OperatingSystem
$cv = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion'
"OS: $($os.Caption) $($cv.CurrentBuild).$($cv.UBR)  PS $($PSVersionTable.PSVersion)"
$s = "$PSScriptRoot\..\..\assets\resources\Get-WindowsServer2028Readiness.ps1"

'--- 1. clean run'
$before = Get-WindowsFeature | Where-Object InstallState -eq Installed | ForEach-Object Name
& $s | Format-Table -AutoSize -Wrap | Out-String -Width 200

'--- 2. with known findings'
$d = 'C:\lab-scripts'; New-Item $d -ItemType Directory -Force | Out-Null
'WScript.Echo "x"' | Set-Content "$d\old.vbs"; 'wmic os get caption' | Set-Content "$d\inv.cmd"; 'cscript //nologo old.vbs' | Set-Content "$d\run.bat"; 'Get-Date' | Set-Content "$d\ok.ps1"
$a = New-ScheduledTaskAction -Execute 'cscript.exe' -Argument "//nologo $d\old.vbs"
$b = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument "-File $d\ok.ps1"
$t = New-ScheduledTaskTrigger -Once -At (Get-Date).AddYears(5)
Register-ScheduledTask -TaskName LabVbs -Action $a -Trigger $t | Out-Null
Register-ScheduledTask -TaskName LabPs -Action $b -Trigger $t | Out-Null
Install-WindowsFeature WINS | Out-Null
$r = & $s -ScriptPath $d
$r | Format-Table -AutoSize -Wrap | Out-String -Width 200
function Check($name, $ok) { if ($ok) { "PASS $name" } else { "FAIL $name"; $script:bad = 1 } }
$bad = 0
"firmware_type=$env:firmware_type  ComputerInfo=$((Get-ComputerInfo -Property BiosFirmwareType).BiosFirmwareType)"
Check 'Firmware read' (@($r | Where-Object { $_.Item -eq 'Legacy BIOS boot' -and $_.Status -ne 'Unknown' }).Count -eq 1)
Check 'WINS in use' (@($r | Where-Object { $_.Item -eq 'WINS' -and $_.Status -eq 'In use' }).Count -eq 1)
Check 'VBScript task' (@($r | Where-Object { $_.Item -eq 'VBScript (scheduled task)' -and $_.Detail -eq '\LabVbs' }).Count -eq 1)
Check 'PowerShell task' (@($r | Where-Object { $_.Item -like 'Windows PowerShell 5.1*' -and $_.Detail -eq '\LabPs' }).Count -eq 1)
Check 'vbs file' (@($r | Where-Object { $_.Item -eq 'VBScript (file)' }).Count -eq 1)
Check 'cscript caller' (@($r | Where-Object { $_.Item -eq 'VBScript (called from)' -and $_.Detail -like '*run.bat' }).Count -eq 1)
Check 'wmic caller' (@($r | Where-Object { $_.Item -eq 'WMIC (called from)' -and $_.Detail -like '*inv.cmd' }).Count -eq 1)
Check 'ok.ps1 not reported' (@($r | Where-Object { $_.Detail -like '*ok.ps1' }).Count -eq 0)
$r | Export-Csv "$d\o.csv" -NoTypeInformation -Encoding UTF8
Check 'CSV rows' (@(Import-Csv "$d\o.csv").Count -eq @($r).Count)

'--- 3. NTLM signing: state and events'
$k = 'HKLM:\SYSTEM\CurrentControlSet\Control\Lsa\MSV1_0'
Get-ItemProperty $k | Select-Object ServerRequireNtlmSign, ClientAllowUnsignedNtlm | Format-List
Get-WinEvent -ListLog 'Microsoft-Windows-NTLM/Operational' | Format-List LogName, IsEnabled, RecordCount
Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System' | Format-List *Ntlm*
$pw = 'Aa1!' + [guid]::NewGuid().ToString('N').Substring(0, 8)
$ErrorActionPreference = 'Continue'
$start = Get-Date
net user labuser $pw /add | Out-Null
net localgroup Administrators labuser /add | Out-Null
net use \\127.0.0.1\IPC$ /user:labuser $pw 2>&1
Start-Sleep 3
Get-WinEvent -LogName 'Microsoft-Windows-NTLM/Operational' -ErrorAction SilentlyContinue | Group-Object Id | Format-Table Count, Name
Get-WinEvent -FilterHashtable @{ LogName = 'Microsoft-Windows-NTLM/Operational'; Id = 4022, 4023; StartTime = $start } -ErrorAction SilentlyContinue | Select-Object -First 3 | ForEach-Object { "ID $($_.Id)"; $_.Message; $_.ToXml() }
net use \\127.0.0.1\IPC$ /delete 2>&1
net user labuser /delete | Out-Null

'--- 4. Windows Update certificates and Secure Boot'
Get-HotFix | Sort-Object InstalledOn -Descending | Select-Object -First 5 HotFixID, Description, InstalledOn | Format-Table
Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\SecureBoot\Servicing' -ErrorAction SilentlyContinue | Format-List UEFICA2023*
exit $bad
