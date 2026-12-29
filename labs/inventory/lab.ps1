# Runs the inventory script on a real Windows machine and checks what it prints.
$ErrorActionPreference = 'Stop'
$out = @(& "$PSScriptRoot\..\..\assets\tools\inventory.ps1")
$out
$v = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion'
if (-not ($out -match "Windows Server .*$($v.CurrentBuild)\.$($v.UBR)$")) { throw 'Windows version missing' }
if (-not ($out -match '^\d+ x PowerShell 7\.\d+\.\d+')) { throw 'PowerShell 7 missing' }
if (-not ($out -match '^\d+ x \.NET \d+\.')) { throw '.NET missing' }
if ($out -match [regex]::Escape($env:COMPUTERNAME)) { throw 'The computer name is in the output' }
$named = @(& "$PSScriptRoot\..\..\assets\tools\inventory.ps1" -WithNames)
if (@($named | Where-Object { $_ -notlike "$env:COMPUTERNAME, *" }).Count) { throw '-WithNames has lines without a name' }
# The same script through PowerShell remoting, plus a server that does not exist.
$remote = @(& "$PSScriptRoot\..\..\assets\tools\inventory.ps1" -ComputerName localhost, no-such-server -WarningVariable w)
if (Compare-Object $out $remote) { $remote; throw 'Remote output differs' }
if (-not ($w -match '^1 not read')) { throw 'The server that failed was not reported' }
$out | Set-Content "$PSScriptRoot\out.txt" -Encoding UTF8
