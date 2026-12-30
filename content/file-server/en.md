slug: migrate-file-server
title: Migrate a file server with robocopy
h1: Migrate a file server without losing permissions: two copies and one check
description: Migrate a Windows file server with robocopy, in two passes, and a script that compares files, permissions and shares. Tested.
deck: robocopy finishing does not mean everything is there. In our test, an open file was left out and only a number said so.
crumb: Migrate files
labels: Systems & Infrastructure · IT Operations
topics: systems-infrastructure it-operations
read: 5 min
date: 2026-12-30
summary: The first copy with people working, the second in the window and a script that proves both are the same.
status: Copy, comparison and shares tested on Windows Server 2022 and 2025, on a single server
aside: Good for = Windows Server 2016 and later as the source | Tool = robocopy, included in Windows | Audience = System administration | Main risk = Permissions and open files | Validation = Partial, detailed in the text
next: If you come from 2016 | What to do with each server | /en/analysis/windows-server-2016-end-of-support/ | When to migrate and when to upgrade. || Before you switch off the old one | Who uses SMBv1? | /en/analysis/audit-smb1-windows-server/ | Scanners and machines that will not see the new one. || That server’s other role | Migrate DHCP | /en/analysis/migrate-dhcp-windows-server-2025/ | With the error Windows Server 2025 gives.
---
> **In short** Copy once with people working. In the window, cut access, copy again and run the comparison. Do not switch off the old server until it comes out empty.

## Before: decide and write down {#before | Before}
- **Many servers or many local permissions?** Look at Microsoft’s [Storage Migration Service](https://learn.microsoft.com/en-us/windows-server/storage/storage-migration-service/overview), which also moves the name and address. This page is for one or two servers.
- **Permissions of local groups.** A permission given to `SERVER\Sales` means nothing on another machine. Change it to a domain group first.
- **Paths written elsewhere.** Shortcuts, macros, backups and scanners point to the old name. Some scanners also [only speak SMBv1](/en/analysis/audit-smb1-windows-server/).

## First copy, with people working {#first | First copy}
On the new server, as administrator:
```
# Copies. /MIR deletes in the destination whatever is not in the source: check both paths.
robocopy \\OLD\D$\Data D:\Data /MIR /COPY:DATSO /DCOPY:DAT /R:1 /W:1 /MT:16 /NP /LOG:C:\copy1.log
```
`DATSO` copies data, attributes, dates, permissions and owner. When it ends, look at the code with `$LASTEXITCODE`:
| Code | What it means |
|---|---|
| 0 to 7 | No errors. 0 means there was nothing new |
| 8 or more | [At least one file was not copied](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/robocopy). Look for it in the log |
In the test we left a file open on purpose. It gave a 9, and only that one was missing.

## The window {#window | The window}
1. Give notice and close access: remove the shares on the old server or leave them read-only.
2. See who is still in: `Get-SmbOpenFile | Select-Object ClientUserName, Path`.
3. Repeat the same command with another log. It only copies what has changed.
4. Compare. Create the shares. Test with an ordinary user, not with the administrator.

## Prove they are the same {#compare | The comparison}
Read-only. It compares existence, size, date and permissions; with `-Hash`, the content too, and it takes much longer.
```
# Read-only / Solo lectura. Compares two folder trees after a copy: missing files, sizes, dates and permissions.
param([Parameter(Mandatory)][string]$Source, [Parameter(Mandatory)][string]$Destination, [switch]$Permissions, [switch]$Hash)
function Get-Tree($root) {
  $root = (Resolve-Path -LiteralPath $root).ProviderPath.TrimEnd('\'); $map = @{}
  Get-ChildItem -LiteralPath $root -Recurse -Force -ErrorAction SilentlyContinue -ErrorVariable script:denied | ForEach-Object { $map[$_.FullName.Substring($root.Length)] = $_ }
  foreach ($e in $script:denied) { Write-Warning "Not read: $($e.TargetObject)" }
  $map
}
$a = Get-Tree $Source; $b = Get-Tree $Destination
foreach ($path in ($a.Keys + $b.Keys | Sort-Object -Unique)) {
  $x = $a[$path]; $y = $b[$path]
  $why = if (-not $y) { 'Missing in destination' } elseif (-not $x) { 'Only in destination' } elseif (-not $x.PSIsContainer) {
    if ($x.Length -ne $y.Length) { 'Size' } elseif ([math]::Abs(($x.LastWriteTimeUtc - $y.LastWriteTimeUtc).TotalSeconds) -gt 2) { 'Date' } elseif ($Hash -and (Get-FileHash -LiteralPath $x.FullName).Hash -ne (Get-FileHash -LiteralPath $y.FullName).Hash) { 'Content' }
  }
  if (-not $why -and $Permissions -and (Get-Acl -LiteralPath $x.FullName).Sddl -ne (Get-Acl -LiteralPath $y.FullName).Sddl) { $why = 'Permissions' }
  if ($why) { [pscustomobject]@{ Problem = $why; Path = $path; SourceSize = $x.Length; DestinationSize = $y.Length } }
}
```
```
.\file-compare.ps1 -Source \\OLD\D$\Data -Destination D:\Data -Permissions |
  Export-Csv .\differences.csv -NoTypeInformation -Encoding UTF8
```
After the second copy it gave zero differences. We changed a permission on a single file and it found it.

## The shares {#shares | Shares}
robocopy does not copy them. Save them on the old server and create them on the new one, changing the path:
```
# On the old server. Read-only.
Get-SmbShare -Special $false | ForEach-Object {
  [pscustomobject]@{ Name = $_.Name; Path = $_.Path; Description = $_.Description; Mode = "$($_.FolderEnumerationMode)"
    Access = @(Get-SmbShareAccess $_.Name | Select-Object AccountName, @{ n = 'Right'; e = { "$($_.AccessRight)" } }, @{ n = 'Type'; e = { "$($_.AccessControlType)" } }) }
} | Export-Clixml C:\shares.xml
```
```
# On the new one. Creates the shares.
foreach ($s in Import-Clixml C:\shares.xml) {
  $p = @{ Name = $s.Name; Path = $s.Path.Replace('E:\Data', 'D:\Data'); FolderEnumerationMode = $s.Mode }
  if ($s.Description) { $p.Description = $s.Description }
  foreach ($r in 'Full', 'Change', 'Read') {
    $who = @($s.Access | Where-Object { $_.Right -eq $r -and $_.Type -eq 'Allow' }).AccountName
    if ($who) { $p["${r}Access"] = $who }
  }
  New-SmbShare @p
  $s.Access | Where-Object Type -eq 'Deny' | ForEach-Object { Block-SmbShareAccess $s.Name -AccountName $_.AccountName -Force }
}
```

## If something goes wrong {#rollback | Going back}
Share again on the old server. That is why it stays: keep it aside, with no access, for at least two weeks. Whatever was saved on the new one since the change has to be brought back by hand.

## What we have not tested {#limits | Limits}
- A copy between two machines over the network. We tested between two folders on the same server, with 202 files, a 265-character path and permissions without inheritance.
- Deduplication, quotas, DFS, encrypted files or millions of files.

## Sources {#sources | Sources}
Read on 30 December 2026.
- [Microsoft: robocopy](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/robocopy): options and exit codes.
- [Microsoft: Storage Migration Service](https://learn.microsoft.com/en-us/windows-server/storage/storage-migration-service/overview): the alternative for large migrations.
- [Consola Abierta: lab](https://github.com/raycbn/consola-abierta/tree/main/labs/guides-ops): `lab-files.ps1`.
