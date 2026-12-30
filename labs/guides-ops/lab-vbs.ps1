$ErrorActionPreference = 'Continue'
"### $((Get-CimInstance Win32_OperatingSystem).Caption)"
"wmic: $((Get-Command wmic -ErrorAction SilentlyContinue).Source) vbscript.dll: $(Test-Path $env:SystemRoot\System32\vbscript.dll) cscript: $((Get-Command cscript).Source)"
Get-WindowsCapability -Online -ErrorAction SilentlyContinue | Where-Object Name -match 'VBSCRIPT|WMIC' | Format-Table Name, State -AutoSize | Out-String
$pairs = @(
 @('wmic os get Caption /value', { "Caption=$((Get-CimInstance Win32_OperatingSystem).Caption)" }),
 @('wmic bios get SerialNumber /value', { "SerialNumber=$((Get-CimInstance Win32_BIOS).SerialNumber)" }),
 @('wmic computersystem get Domain /value', { "Domain=$((Get-CimInstance Win32_ComputerSystem).Domain)" }),
 @('wmic cpu get NumberOfCores /value', { (Get-CimInstance Win32_Processor | ForEach-Object { "NumberOfCores=$($_.NumberOfCores)" }) -join '|' }),
 @('wmic logicaldisk where DeviceID="C:" get Size /value', { "Size=$((Get-CimInstance Win32_LogicalDisk -Filter "DeviceID='C:'").Size)" }),
 @('wmic service where Name="wuauserv" get StartMode /value', { "StartMode=$((Get-CimInstance Win32_Service -Filter "Name='wuauserv'").StartMode)" }),
 @('wmic process where Name="lsass.exe" get ProcessId /value', { "ProcessId=$((Get-CimInstance Win32_Process -Filter "Name='lsass.exe'").ProcessId)" }),
 @('wmic share where Name="C$" get Path /value', { "Path=$((Get-CimInstance Win32_Share -Filter "Name='C$'").Path)" }))
if (Get-Command wmic -ErrorAction SilentlyContinue) { foreach ($p in $pairs) { $a = ((cmd /c $p[0] 2>&1) -join "`n" -split '[\r\n]+' | ForEach-Object Trim | Where-Object { $_ }) -join '|'; $b = & $p[1]; '{0} | {1} | {2}' -f $(if ($a -eq $b) { 'SAME' } else { "DIFF [$a] [$b]" }), $p[0], '' } } else { 'wmic is not here'; foreach ($p in $pairs) { & $p[1] } }
Set-Content C:\t.vbs @'
Set fso = CreateObject("Scripting.FileSystemObject")
Set f = fso.CreateTextFile("C:\vbs.txt", True)
Set net = CreateObject("WScript.Network")
f.WriteLine net.ComputerName
f.WriteLine Year(DateAdd("d", -7, Now))
Set sh = CreateObject("WScript.Shell")
f.WriteLine sh.RegRead("HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\CurrentBuild")
f.WriteLine sh.ExpandEnvironmentStrings("%SystemRoot%")
f.Close
'@
cscript //nologo C:\t.vbs; "cscript exit $LASTEXITCODE"
$ps = @($env:COMPUTERNAME, (Get-Date).AddDays(-7).Year, (Get-ItemPropertyValue 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion' CurrentBuild), $env:SystemRoot) -join '|'
"VBS vs PS: $(((Get-Content C:\vbs.txt) -join '|') -eq $ps)"
"slmgr: $(Test-Path $env:SystemRoot\System32\slmgr.vbs) winrm.cmd: $(Test-Path $env:SystemRoot\System32\winrm.vbs)"
"Finder:"; Set-Content C:\call.cmd 'wmic os get caption'; New-Item -ItemType Directory C:\Scripts -Force | Out-Null; Copy-Item C:\t.vbs, C:\call.cmd C:\Scripts
Get-ChildItem C:\Scripts -Recurse -File -Include *.vbs, *.cmd, *.bat, *.ps1 | Where-Object { $_.Extension -eq '.vbs' -or (Select-String -LiteralPath $_.FullName -Pattern '\bwmic(\.exe)?\s|\b[cw]script(\.exe)?\s|\.vbs\b' -Quiet) } | Select-Object -ExpandProperty FullName
