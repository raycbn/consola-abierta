slug: migrate-dhcp-windows-server-2025
title: Migrate DHCP to Windows Server 2025 (error 20138)
h1: Migrating DHCP to Windows Server 2025 and the “Network Access Protection” error 20138
description: Import-DhcpServer gives error 20138 on Windows Server 2025. What it is, why it can leave you without scopes and how to migrate DHCP with leases. Tested.
deck: The import command complains about a feature that no longer exists. If your script stops at the first error, the new server is left empty.
crumb: Migrate DHCP
labels: Systems & Infrastructure · IT Operations
topics: systems-infrastructure it-operations
read: 4 min
date: 2026-12-30
summary: The error reproduced, why it happens, how to import properly and the check that proves it.
status: Export, error and import reproduced on Windows Server 2022 and 2025
aside: Product = Windows DHCP server | Error = 20138, Network Access Protection | Audience = System administration · Networks | Main risk = Two servers handing out addresses at once, or none | Validation = Tested in a public lab, on a single server
next: From the same server | Migrate the files | /en/analysis/migrate-file-server/ | Two copies and a comparison. || If you come from 2016 | What to do with each server | /en/analysis/windows-server-2016-end-of-support/ | Support ends on 12 January. || Other codes | Windows Update errors | /en/windows-update-errors/ | What it means and what to look at.
---
> **In short** On Windows Server 2025, `Import-DhcpServer` shows error 20138 but carries on and imports everything. It only really fails if your console or script stops at the first error. Import with `-ErrorAction SilentlyContinue`, keep the errors and check the result.

## The error {#error | The error}
```
Import-DhcpServer : Failed to set server configuration on DHCP server SRV-NEW. :
Network Access Protection is not supported by the server. (20138)
```
Network Access Protection, NAP, was an old feature for checking machines before giving them network access. The exported file still carries its fields, even when they are off. Windows Server 2025 refuses them.
We reproduced it with a file exported on Windows Server 2025 itself. It does not appear on Windows Server 2022.
| How it is imported | Result on Windows Server 2025 |
|---|---|
| With `$ErrorActionPreference = 'Stop'` or `-ErrorAction Stop` | It stops at the error: **0 scopes** |
| Without stopping on errors | Two 20138 warnings and **everything imported** |
| Removing the NAP fields from the file | Not possible: the file is no longer valid |

## Prepare {#prepare | Prepare}
1. Install the role on the new server: `Install-WindowsFeature DHCP -IncludeManagementTools`.
2. Lower the lease time a few days before, if it is long. Machines will come back to ask sooner.
3. Write down who forwards requests: routers with “IP helper” point to the old address.
4. Do you have failover between two servers? Follow [Microsoft’s guide for that case](https://learn.microsoft.com/en-us/windows-server/networking/technologies/dhcp/migrate-existing-dhcp-failover).

## Export and import {#move | The move}
In the window. First, on the old server:
```
# Exports. Changes nothing yet.
Export-DhcpServer -File C:\dhcp\dhcp.xml -Leases -Force
# Stops handing out addresses, so nobody gets one that the new server does not know about.
Stop-Service DHCPServer; Set-Service DHCPServer -StartupType Disabled
```
Copy the file to the new server, and there:
```
# Changes the local DHCP server.
New-Item -ItemType Directory C:\dhcp -Force | Out-Null
Import-DhcpServer -File C:\dhcp\dhcp.xml -BackupPath C:\dhcp\before -Leases -Force -ErrorAction SilentlyContinue -ErrorVariable problems
$problems | ForEach-Object FullyQualifiedErrorId | Sort-Object -Unique
```
If that list only shows `DHCP 20138`, it is the known warning. **If it shows another one, stop and read it.**

## Check {#verify | Check}
Run this on both servers and compare. Read-only:
```
Get-DhcpServerv4Scope | ForEach-Object {
  [pscustomobject]@{
    Scope        = $_.ScopeId; State = $_.State
    Reservations = @(Get-DhcpServerv4Reservation -ScopeId $_.ScopeId).Count
    Leases       = @(Get-DhcpServerv4Lease -ScopeId $_.ScopeId -AllLeases).Count
    Options      = @(Get-DhcpServerv4OptionValue -ScopeId $_.ScopeId -All).Count
  }
}
Get-DhcpServerv4OptionValue -All | Select-Object OptionId, Name, Value
```
In the test we compared scopes, options, exclusions, reservations and leases: identical before and after.

## Go live {#golive | Go live}
1. Authorise it in the domain: `Add-DhcpServerInDC`. Remove the old one’s authorisation with `Remove-DhcpServerInDC`.
2. Change the routers that forward requests.
3. On a machine: `ipconfig /release`, `ipconfig /renew`, and look in `ipconfig /all` at which server answered.
4. If something goes wrong, stop the new one, enable the old one and authorise it again.

## What we have not tested {#limits | Limits}
- Two different servers: we exported, emptied and imported on the same one. A file from [Windows Server 2016](/en/analysis/windows-server-2016-end-of-support/) or 2022 imported into 2025 should behave the same, but we have not seen it.
- Authorisation in a domain, IPv6, failover and policies.

## Sources {#sources | Sources}
Read on 30 December 2026.
- [Microsoft: Import-DhcpServer](https://learn.microsoft.com/en-us/powershell/module/dhcpserver/import-dhcpserver): parameters.
- [Microsoft: migrate a DHCP server](https://learn.microsoft.com/en-us/windows-server/networking/technologies/dhcp/migrate-dhcp-server): the other method, with the migration tools, and the way back.
- [Consola Abierta: lab](https://github.com/raycbn/consola-abierta/tree/main/labs/guides-ops): `lab-dhcp.ps1`, with the error reproduced.
