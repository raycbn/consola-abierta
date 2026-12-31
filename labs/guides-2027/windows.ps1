$ErrorActionPreference = 'Stop'
function Check($what, $ok) { if ($ok) { "PASS $what" } else { throw "FAIL $what" } }
$here = $PSScriptRoot
$scripts = "$PSScriptRoot\..\..\powershell\scripts"
# SMBv1: a client that only speaks SMBv1 connects to this server, where SMBv1 is not installed.
function Send-Smb1 {
  $body = [byte[]]@(2) + [Text.Encoding]::ASCII.GetBytes('NT LM 0.12') + [byte[]]@(0)
  $smb = [byte[]](0xFF, 0x53, 0x4D, 0x42, 0x72, 0, 0, 0, 0, 0x18, 1, 0x28) + (New-Object byte[] 20) + [byte[]]@(0) + [byte[]]($body.Length, 0) + $body
  $packet = [byte[]](0, 0, 0, $smb.Length) + $smb
  $c = New-Object Net.Sockets.TcpClient('127.0.0.1', 445); $c.GetStream().Write($packet, 0, $packet.Length); Start-Sleep 1; $c.Close(); Start-Sleep 2
}
Check 'SMBv1 is not installed' ((Get-WindowsFeature FS-SMB1-SERVER).InstallState -ne 'Installed')
Send-Smb1
Check 'without auditing there is no client' (-not (& "$here\smb1-report.ps1"))
Set-SmbServerConfiguration -AuditSmb1Access $true -Force
Send-Smb1; Send-Smb1
$r = @(& "$here\smb1-report.ps1"); $r | Format-Table | Out-String
Check 'with auditing the report names the client, even with SMBv1 uninstalled' ($r.Count -eq 1 -and $r[0].Client -eq '127.0.0.1' -and $r[0].Count -eq 2 -and $r[0].Last)
$same = @(& "$scripts\Get-Smb1Client.ps1")
Check 'Get-Smb1Client gives the same answer' ($same.Count -eq 1 -and $same[0].Client -eq $r[0].Client -and $same[0].Count -eq $r[0].Count -and $same[0].Last -eq $r[0].Last)
Check 'event 1001 also appears' (Get-WinEvent -FilterHashtable @{ LogName = 'Microsoft-Windows-SMBServer/Operational'; Id = 1001 })
# EWS search
$t = Join-Path $env:TEMP ('ews' + [guid]::NewGuid()); New-Item -ItemType Directory "$t\app", "$t\clean" | Out-Null
'<add key="url" value="https://outlook.office365.com/EWS/Exchange.asmx" />' | Set-Content "$t\app\app.config"
'Add-Type -Path Microsoft.Exchange.WebServices.dll' | Set-Content "$t\app\room.ps1"
'x' | Set-Content "$t\app\Microsoft.Exchange.WebServices.dll"
'https://graph.microsoft.com' | Set-Content "$t\clean\new.config"
$f = @(& "$here\ews-search.ps1" -Path $t); $f | Format-Table | Out-String
$mine = @($f | Where-Object { $_.FullName -match 'ews[0-9a-f-]{36}' } | ForEach-Object { Split-Path $_.FullName -Leaf } | Sort-Object)
Check 'EWS search finds the three files and not the clean one' (($mine -join ' ') -eq 'app.config Microsoft.Exchange.WebServices.dll room.ps1')
$same = @(& "$scripts\Find-EwsUsage.ps1" -Path $t)
Check 'Find-EwsUsage gives the same answer' ((($same.FullName | Sort-Object) -join '|') -eq (($f.FullName | Sort-Object) -join '|'))
$time = Measure-Command { & "$here\ews-search.ps1" | Out-Null }; "Default folders took $([int]$time.TotalSeconds) s"
# LAPS: what a server that is not in a domain can prove
Get-Command -Module LAPS | Format-Table Name | Out-String
Check 'LAPS cmdlets are in the system' (Get-Command Get-LapsADPassword, Invoke-LapsPolicyProcessing, Reset-LapsPassword, Get-LapsDiagnostics)
Check 'LAPS log exists' (Get-WinEvent -ListLog 'Microsoft-Windows-LAPS/Operational')
