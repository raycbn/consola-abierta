$ErrorActionPreference = 'Stop'; "### $((Get-CimInstance Win32_OperatingSystem).Caption)"
$s = 'C:\src'; $d = 'C:\dst'; New-Item -ItemType Directory "$s\Ventas\Año 2026", "$s\RRHH" -Force | Out-Null
1..200 | ForEach-Object { Set-Content "$s\Ventas\f$_.txt" ("x" * $_) }; Set-Content "$s\RRHH\nominas.txt" 'secret'; Set-Content "$s\Ventas\Año 2026\ñandú.txt" 'x'
$long = "$s\" + (('carpeta-larga-' * 3) + '\') * 6; [IO.Directory]::CreateDirectory("\\?\$long") | Out-Null; [IO.File]::WriteAllText("\\?\$($long)fin.txt", 'long'); "long path: $($long.Length)"
$g = New-LocalGroup LabRRHH; $acl = Get-Acl "$s\RRHH"; $acl.SetAccessRuleProtection($true, $false); foreach ($i in 'BUILTIN\Administrators', 'NT AUTHORITY\SYSTEM', "$env:COMPUTERNAME\LabRRHH") { $acl.AddAccessRule((New-Object Security.AccessControl.FileSystemAccessRule($i, 'FullControl', 'ContainerInherit,ObjectInherit', 'None', 'Allow'))) }; Set-Acl "$s\RRHH" $acl
New-SmbShare Ventas -Path "$s\Ventas" -FullAccess Administrators -ReadAccess Everyone -Description 'Lab' | Out-Null; New-SmbShare RRHH -Path "$s\RRHH" -FullAccess "$env:COMPUTERNAME\LabRRHH" -FolderEnumerationMode AccessBased | Out-Null
$lock = [IO.File]::Open("$s\Ventas\f7.txt", 'Open', 'ReadWrite', 'None')
robocopy $s $d /MIR /COPY:DATSO /DCOPY:DAT /R:1 /W:1 /MT:16 /NP /NFL /NDL /LOG:C:\copy1.log | Out-Null; "first pass exit $LASTEXITCODE"
$x = & "$PSScriptRoot\file-compare.ps1" $s $d -Permissions; $x | Format-Table -AutoSize | Out-String; if (@($x | Where-Object Problem -eq 'Missing in destination').Count -ne 1) { throw 'expected one locked file' }
$lock.Close(); Set-Content "$s\Ventas\f9.txt" 'changed later'; Remove-Item "$s\Ventas\f10.txt"
robocopy $s $d /MIR /COPY:DATSO /DCOPY:DAT /R:1 /W:1 /MT:16 /NP /NFL /NDL /LOG:C:\copy2.log | Out-Null; "second pass exit $LASTEXITCODE"
$x = @(& "$PSScriptRoot\file-compare.ps1" $s $d -Permissions -Hash); "differences after second pass: $($x.Count)"; if ($x.Count) { $x | Format-Table; throw 'different' }
"ACL kept: $((Get-Acl $d\RRHH).Sddl -eq (Get-Acl $s\RRHH).Sddl)"
icacls "$d\Ventas\f1.txt" /grant Everyone:F | Out-Null; $x = @(& "$PSScriptRoot\file-compare.ps1" $s $d -Permissions); "after touching one ACL: $($x.Problem) $($x.Path)"; if ($x.Problem -ne 'Permissions') { throw 'acl check' }
# Shares: export, rebuild on the new path
$file = 'C:\shares.xml'; Get-SmbShare -Special $false | Where-Object Name -in 'Ventas', 'RRHH' | ForEach-Object { [pscustomobject]@{ Name = $_.Name; Path = $_.Path; Description = $_.Description; Mode = "$($_.FolderEnumerationMode)"; Access = @(Get-SmbShareAccess $_.Name | Select-Object AccountName, @{ n = 'Right'; e = { "$($_.AccessRight)" } }, @{ n = 'Type'; e = { "$($_.AccessControlType)" } }) } } | Export-Clixml $file
$before = Get-SmbShare Ventas, RRHH | Get-SmbShareAccess | Sort-Object Name, AccountName | ForEach-Object { "$($_.Name)|$($_.AccountName)|$($_.AccessRight)|$($_.AccessControlType)" }
Remove-SmbShare Ventas, RRHH -Force
foreach ($sh in Import-Clixml $file) {
  $p = @{ Name = $sh.Name; Path = $sh.Path.Replace($s, $d); FolderEnumerationMode = $sh.Mode }; if ($sh.Description) { $p.Description = $sh.Description }
  foreach ($r in 'Full', 'Change', 'Read') { $who = @($sh.Access | Where-Object { $_.Right -eq $r -and $_.Type -eq 'Allow' }).AccountName; if ($who) { $p["${r}Access"] = $who } }
  New-SmbShare @p | Out-Null
  $sh.Access | Where-Object Type -eq 'Deny' | ForEach-Object { Block-SmbShareAccess $sh.Name -AccountName $_.AccountName -Force | Out-Null }
}
$after = Get-SmbShare Ventas, RRHH | Get-SmbShareAccess | Sort-Object Name, AccountName | ForEach-Object { "$($_.Name)|$($_.AccountName)|$($_.AccessRight)|$($_.AccessControlType)" }
"$($after -join "`n")"; "shares equal: $(($before -join ';') -eq ($after -join ';')) mode $((Get-SmbShare RRHH).FolderEnumerationMode)"; if (($before -join ';') -ne ($after -join ';')) { throw 'share access' }
"open sessions cmd:"; Get-SmbOpenFile | Measure-Object | Select-Object -ExpandProperty Count
