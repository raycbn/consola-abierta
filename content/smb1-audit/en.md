slug: audit-smb1-windows-server
title: Audit SMBv1 on Windows Server
h1: Who still uses SMBv1 on your network: find out before Windows Server 2028
description: Find printers, scanners and computers that still use SMBv1. Auditing tested on Windows Server 2022 and 2025, even with SMBv1 already uninstalled.
deck: Windows Server 2028 no longer includes SMBv1 or lets you turn it on. A log that few people enable gives you the address of every device that tries.
crumb: Audit SMBv1
labels: Systems & Infrastructure · Security
topics: systems-infrastructure it-operations
read: 5 min
date: 2026-12-30
summary: How to turn on auditing, a tested report with the address of each client and the order to remove SMBv1 without cutting anyone off.
status: Auditing and report tested on Windows Server 2022 and 2025
aside: Product = Windows Server 2016 to 2025 | Deadline = The next version of Windows Server | Audience = System administration · Security | Main risk = Scanners and old devices that save to shared folders | Validation = Tested in a public lab
next: The next version | What Windows Server 2028 removes | /en/analysis/windows-server-2028-removed-features/ | The full list and a script that tells you what you use. || Same problem, other protocol | NTLM signing in May 2027 | /en/analysis/ntlm-signing-required-may-2027/ | Find the clients that will be refused. || Check your servers | Version checker | /en/version-checker/ | Paste your list and see what each one lacks.
---
> **In short** Turn on SMBv1 auditing on your file servers, leave it for a month and run the report on this page. It works even if SMBv1 is already uninstalled: we checked. Then fix each client and remove SMBv1 where it is still present.

## Why now {#why | Why now}
SMBv1 is the old protocol for sharing files, and Microsoft advises against it because of its security flaws. It has not been installed by default since Windows Server 2019. In [the Windows Server 2028 preview](https://learn.microsoft.com/en-us/windows-server/storage/file-server/troubleshoot/detect-enable-and-disable-smbv1-v2-v3) it is gone and you cannot turn it on, and [other features go with it](/en/analysis/windows-server-2028-removed-features/).
The devices that still use it are rarely PCs. They are scanners that save to a folder, multifunction printers, workshop machines and old network drives.

## Step 1: see the state of each server {#status | State}
```
# Read-only.
Get-SmbServerConfiguration | Select-Object EnableSMB1Protocol, AuditSmb1Access
Get-WindowsFeature FS-SMB1* | Format-Table Name, InstallState
```

## Step 2: turn on auditing {#audit | Auditing}
```
# Changes a server setting. It does not restart anything or cut connections.
Set-SmbServerConfiguration -AuditSmb1Access $true
```
From then on, each SMBv1 attempt writes event 3000 in the `Microsoft-Windows-SMBServer/Audit` log, with the client's address.
> **It also helps if you already removed it** In our test SMBv1 was not installed. A client that only spoke SMBv1 was refused, and event 3000 still recorded its address. Without auditing, all you get is event 1001 in the operational log, which reports the attempt but not who made it.

## Step 3: run the report {#script | Report}
```
# Read-only. Who used SMBv1.
Get-WinEvent -FilterHashtable @{ LogName = 'Microsoft-Windows-SMBServer/Audit'; Id = 3000 } -ErrorAction SilentlyContinue |
  Group-Object { [string]$_.Properties[0].Value } |
  Select-Object @{ n = 'Client'; e = { $_.Name } }, Count,
    @{ n = 'Last'; e = { ($_.Group | Measure-Object TimeCreated -Maximum).Maximum } } |
  Sort-Object Last -Descending
```
It returns one row per client, with the number of attempts and the last one. To read several servers at once:
```
Invoke-Command -ComputerName files1, files2 -FilePath .\smb1-report.ps1 |
  Select-Object PSComputerName, Client, Count, Last
```
This second command needs PowerShell remoting, and we have not tested it between two servers. Leave auditing on for at least a month: a scanner used at month-end will not show up in one week. The log has a maximum size and drops the oldest events, so save the report every week.

## Step 4: fix each client {#fix | Fixes}
| What it is | What to do |
|---|---|
| Printer or scanner | Look for newer firmware and turn on SMBv2 or SMBv3 in its network menu |
| Network drive | Raise the minimum SMB version in its settings |
| Windows XP or Server 2003 | They have no SMBv2. Isolate or replace them |
| A machine that cannot be updated | Change the method: email, SFTP or an isolated computer in between |
| An address nobody recognises | Look it up in DHCP and on the switch before you block it |

## Step 5: remove it {#remove | Remove it}
Disable it first, because you can undo that in a second:
```
Set-SmbServerConfiguration -EnableSMB1Protocol $false
```
If nobody complains for a few weeks, remove the feature. This needs a restart:
```
Uninstall-WindowsFeature FS-SMB1
```
Take more care with domain controllers: an old computer may need SMBv1 to read its policies. Leave auditing on afterwards, because it will keep telling you who tries. We did not test the removal, because the lab servers already came without SMBv1.

## Sources {#sources | Sources}
Read on 30 December 2026.
- [Microsoft — SMBv1, SMBv2 and SMBv3](https://learn.microsoft.com/en-us/windows-server/storage/file-server/troubleshoot/detect-enable-and-disable-smbv1-v2-v3): auditing, disabling and versions.
- [Consola Abierta — public lab](https://github.com/raycbn/consola-abierta/tree/main/labs/guides-2027): the scripts and tests behind this page.
