slug: slow-wsus-maintenance
title: Slow or full WSUS: maintenance in order
h1: WSUS is slow or filling up: what to look at and in which order to clean it
description: A read-only check, the WSUS maintenance order that Microsoft gives and the WsusPool settings. Tested on Windows Server 2022 and 2025.
deck: It is almost always the same: superseded updates nobody declines, a database without indexes and an IIS pool with factory values.
crumb: Slow WSUS
labels: IT Operations · Systems & Infrastructure
topics: it-operations systems-infrastructure
read: 5 min
date: 2026-12-30
summary: A one-minute picture of the server, the five steps in their order and the IIS values Microsoft recommends.
status: Check, cleanup and indexes tested on a freshly installed WSUS, on Windows Server 2022 and 2025
aside: Product = WSUS | Symptoms = Errors 0x80244022 and 0x8024401c, a console that hangs, a full disk | Audience = System administration | Main risk = Cleaning a hierarchy in the wrong order | Validation = Partial, detailed in the text
next: And in the medium term | Replacing WSUS | /en/analysis/replace-wsus/ | Real deadlines and alternatives. || A specific error | Windows Update codes | /en/windows-update-errors/ | What it means and what to look at. || Inventory | What depends on your WSUS | /en/resources/wsus-inventory-powershell/ | Read-only script.
---
> **In short** Run the check. Then: database backup, indexes, reindex, decline what is superseded and clean up, in that order. In a hierarchy, decline from the top down and clean from the bottom up.

## A picture in one minute {#health | Check}
On the WSUS server, as administrator and with Windows PowerShell 5.1. Read-only. The WSUS commands [are blocked in PowerShell 7](/en/analysis/scheduled-tasks-powershell-7/).
```
# Read-only / Solo lectura. Run on the WSUS server as administrator. What usually makes WSUS slow, in one look.
$wsus = Get-WsusServer
$scope = New-Object Microsoft.UpdateServices.Administration.UpdateScope
Import-Module WebAdministration
$pool = 'IIS:\AppPools\WsusPool'; $s = $wsus.GetStatus(); $sync = $wsus.GetSubscription().GetLastSynchronizationInfo()
$clients = New-Object Microsoft.UpdateServices.Administration.ComputerTargetScope; $clients.ToLastReportedStatusTime = (Get-Date).AddDays(-30)
$drive = (Get-Item $wsus.GetConfiguration().LocalContentCachePath -ErrorAction SilentlyContinue).PSDrive
[pscustomobject]@{
  Updates = $s.UpdateCount; Declined = $s.DeclinedUpdateCount; ExpiredNotDeclined = $s.ExpiredUpdateCount
  Clients = $s.ComputerTargetCount; ClientsSilent30Days = $wsus.GetComputerTargetCount($clients)
  LastSync = $sync.EndTime; LastSyncResult = $sync.Result
  PoolState = (Get-WebAppPoolState WsusPool).Value; PoolQueue = (Get-Item $pool).queueLength
  PoolPrivateMemoryKB = (Get-ItemProperty $pool recycling.periodicrestart.privateMemory).Value
  FreeContentGB = if ($drive) { [math]::Round($drive.Free / 1GB, 1) }
}
```
| If you see… | Look at |
|---|---|
| `PoolState` other than `Started` | The IIS pool has gone down: that is why clients get error 503 |
| `PoolQueue` at 1000 or a limit in `PoolPrivateMemoryKB` | The factory values. In our new installations, 1000 and 4,294,967 KB |
| High `ExpiredNotDeclined` | Nobody has cleaned up for a while |
| High `ClientsSilent30Days` | Machines that no longer exist or do not report |

## The order Microsoft gives {#order | The order}
Its [maintenance guide](https://learn.microsoft.com/en-us/troubleshoot/mem/configmgr/update-management/wsus-maintenance-guide) asks for it once a month, without synchronising in the meantime.
1. **Back up** the SUSDB database.
2. **Two indexes**, once only.
3. **Reindex** the database.
4. **Decline superseded updates.**
5. **Clean up the server.** If you declined many, reindex again.
> **In a hierarchy, the order depends on the step** Decline from the top down, starting with the main server. Clean and reindex from the bottom up, finishing one level before the next. On a replica nothing is declined: it inherits it.

## The indexes {#indexes | Indexes}
With SQL Server Management Studio. If you use the internal database, the server is `\\.\pipe\MICROSOFT##WID\tsql\query`. This script can be run twice without an error:
```
USE SUSDB;
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'nclLocalizedPropertyID')
  CREATE NONCLUSTERED INDEX nclLocalizedPropertyID ON dbo.tbLocalizedPropertyForRevision (LocalizedPropertyID);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'nclSupercededUpdateID')
  CREATE NONCLUSTERED INDEX nclSupercededUpdateID ON dbo.tbRevisionSupersedesUpdate (SupersededUpdateID);
```
Microsoft publishes the reindex script in its guide.

## Decline what is superseded {#decline | Decline}
Count first. [Above 1,500](https://learn.microsoft.com/en-us/troubleshoot/mem/configmgr/update-management/wsus-maintenance-guide), Microsoft warns of problems on the server and the clients:
```
SELECT COUNT(UpdateID) FROM vwMinimalUpdate WHERE IsSuperseded = 1 AND Declined = 0;
```
Use the script in that same guide, `Decline-SupersededUpdatesWithExclusionPeriod.ps1`, and run it first with `-SkipDecline`: it says how many it would decline without touching anything. Leave a margin of 30 or 60 days so you do not decline something you are still deploying.

## The cleanup, step by step {#cleanup | Cleanup}
The wizard does it all at once and, on a neglected server, it times out. In parts you know which one gets stuck and can repeat it:
```
# Deletes WSUS data. Take the backup first.
$wsus = Get-WsusServer
foreach ($step in 'DeclineExpiredUpdates', 'CleanupObsoleteUpdates', 'CompressUpdates', 'CleanupObsoleteComputers', 'CleanupUnneededContentFiles') {
  $p = @{ UpdateServer = $wsus; $step = $true }
  "$step -> $(Invoke-WsusServerCleanup @p)"
}
```
If `CleanupObsoleteUpdates` times out, repeat it: it gets a little further each time.

## The IIS settings {#iis | IIS}
In IIS Manager, Application Pools, `WsusPool`, Advanced Settings. They are [Microsoft’s values](https://learn.microsoft.com/en-us/troubleshoot/mem/configmgr/update-management/windows-server-update-services-best-practices):
| Setting | Value | Factory |
|---|---|---|
| Queue Length | 2000 | 1000 |
| Idle Time-out (minutes) | 0 | 20 |
| Ping Enabled | False | True |
| Private Memory Limit (KB) | 0, no limit | Limited |
| Regular Time Interval (minutes) | 0 | 1740 |
Without a limit, WSUS can use a lot of memory: Microsoft mentions more than 24 GB while it builds the cache with 17,000 updates. If the server does other things, keep an eye on it.

## What we have not tested {#limits | Limits}
- A large, neglected database. We tested the steps on a freshly installed WSUS with no updates: it shows that the commands work, not how long they take on yours.
- A real hierarchy, Microsoft’s decline script or SQL Server on another machine.

## Sources {#sources | Sources}
Read on 30 December 2026.
- [Microsoft: complete WSUS maintenance guide](https://learn.microsoft.com/en-us/troubleshoot/mem/configmgr/update-management/wsus-maintenance-guide): order, indexes, scripts and hierarchies.
- [Microsoft: WSUS best practices](https://learn.microsoft.com/en-us/troubleshoot/mem/configmgr/update-management/windows-server-update-services-best-practices): WsusPool values and memory.
- [Consola Abierta: lab](https://github.com/raycbn/consola-abierta/tree/main/labs/guides-ops): `lab-wsus.ps1`.
