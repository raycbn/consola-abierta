slug: laps-overdue-passwords
title: LAPS: passwords that do not rotate
h1: LAPS installed does not mean LAPS working: find the passwords that do not rotate
description: A read-only script that lists computers with no LAPS password or an overdue rotation, without reading any password. Causes and fixes.
deck: An applied policy is reassuring. The proof that LAPS works is that each computer's expiry date is still in the future.
crumb: Overdue LAPS
labels: Systems & Infrastructure · Security
topics: systems-infrastructure it-operations automation-engineering
read: 5 min
date: 2026-12-30
summary: A script that reads only the dates, how to read each status, the events that explain a failure and the move from legacy LAPS.
status: The script's search and rules were tested against a Samba domain · LAPS commands and log seen on Windows Server 2022 and 2025 · not tested in a Microsoft domain
aside: Product = Windows LAPS and legacy LAPS | Scope = Active Directory | Audience = System administration · Security | Main risk = The same local password for years | Validation = Partial, explained in the text
next: Domain security | NTLM signing in May 2027 | /en/analysis/ntlm-signing-required-may-2027/ | Find the clients that will be refused. || Check your servers | Version checker | /en/version-checker/ | Paste your list and see what each one lacks. || Another audit to do | Who uses SMBv1 | /en/analysis/audit-smb1-windows-server/ | A log that gives the address of each device.
---
> **In short** Each computer with LAPS stores in Active Directory the date when its password must change. If that date has passed, rotation is broken. The script on this page checks them all in a moment and reads no passwords.

## What the script checks {#idea | The idea}
LAPS gives the local administrator of each computer a different, temporary password. The computer checks every hour whether it is time to change it. When it does, it stores the new one and [writes the next expiry date](https://learn.microsoft.com/en-us/windows-server/identity/laps/laps-concepts-overview).
That is why a past date on a running computer is a clear sign. It does not depend on what the policy says.

## The script {#script | Script}
Run it with PowerShell on a computer in the domain. It does not need the Active Directory module.
```
# Read-only. It never reads a password.
param([int]$ActiveDays = 30, [int]$GraceDays = 2)
$since = (Get-Date).AddDays(-$ActiveDays).ToFileTimeUtc()
$search = New-Object System.DirectoryServices.DirectorySearcher("(&(objectCategory=computer)(operatingSystem=Windows*)(!(userAccountControl:1.2.840.113556.1.4.803:=2))(!(userAccountControl:1.2.840.113556.1.4.803:=8192))(!(servicePrincipalName=MSClusterVirtualServer/*))(lastLogonTimestamp>=$since))")
$search.PageSize = 500
$null = $search.PropertiesToLoad.AddRange([string[]]('name', 'operatingSystem', 'msLAPS-PasswordExpirationTime', 'ms-Mcs-AdmPwdExpirationTime'))
$search.FindAll() | ForEach-Object {
  $p = $_.Properties
  $new = $p['mslaps-passwordexpirationtime']; $old = $p['ms-mcs-admpwdexpirationtime']
  $stamp = if ($new.Count) { $new[0] } elseif ($old.Count) { $old[0] }
  $expires = if ($stamp) { [datetime]::FromFileTimeUtc([long]$stamp) }
  [pscustomobject]@{
    Computer = [string]$p['name'][0]
    System   = [string]$p['operatingsystem'][0]
    Store    = if ($new.Count) { 'Windows LAPS' } elseif ($old.Count) { 'Legacy LAPS' } else { 'None' }
    Expires  = $expires
    Status   = if (-not $stamp) { 'NoPassword' } elseif ($expires -lt (Get-Date).ToUniversalTime().AddDays(-$GraceDays)) { 'Overdue' } else { 'OK' }
  }
} | Sort-Object Status, Computer
```
It looks at enabled Windows computers that have signed in to the domain in the last 30 days. It leaves out domain controllers. To see only the problems:
```
.\laps-overdue.ps1 | Where-Object Status -ne 'OK' | Export-Csv .\laps.csv -NoTypeInformation
```
> **Keep that file safe** It has no passwords, but it is a list of your least protected computers.

## How to read the result {#read | Result}
| Status | Meaning | First step |
|---|---|---|
| OK | The next rotation is in the future | Nothing |
| Overdue | It was due more than two days ago | Read the log on that computer |
| NoPassword | It has never stored one, or your account cannot see the date | Check permissions and policy |
| Store = Legacy LAPS | It still uses the old LAPS | Plan the change |
If **every** computer shows NoPassword, suspect permissions or a schema that was never extended before you suspect the computers.

## Find out why it fails {#why | Causes}
On the affected computer, as administrator:
```
Invoke-LapsPolicyProcessing
Get-WinEvent -LogName 'Microsoft-Windows-LAPS/Operational' -MaxEvents 20 |
  Format-Table TimeCreated, Id, Message -Wrap
```
The first command forces the process, and it can change the password if it is due. Look for these events in [the log](https://learn.microsoft.com/en-us/windows-server/identity/laps/laps-management-event-log):
| Event | What it says |
|---|---|
| 10004 | The process ended well |
| 10005 | The process failed, with an error code |
| 10018 | It stored the new password in Active Directory |
| 10020 | It changed the password of the local account |
The usual causes are that the computer has no permission to write its own password in that organisational unit, that the policy does not reach it, that it cannot reach a domain controller, or that nobody extended the schema.

## If you still have legacy LAPS {#legacy | Legacy LAPS}
[Microsoft has deprecated it](https://learn.microsoft.com/en-us/windows-server/identity/laps/laps-overview), and newer Windows versions block its installer. Its replacement has been part of Windows Server 2019, 2022 and 2025 since the April 2023 update. Windows Server 2016 is not on its list of supported systems, which is one more reason to [retire those servers](/en/analysis/windows-server-2016-end-of-support/).

## What we tested and what we did not {#tested | What is tested}
- **Tested:** the search and the date rules, against a Samba domain with computers that were correct, overdue, without a password, inactive and disabled.
- **Tested:** that the LAPS commands and log exist on Windows Server 2022 and 2025.
- **Not tested:** the whole script against Microsoft domain controllers, and a real rotation. Try it first on a small organisational unit.

## Sources {#sources | Sources}
Read on 30 December 2026.
- [Microsoft — Windows LAPS](https://learn.microsoft.com/en-us/windows-server/identity/laps/laps-overview): supported systems and status of legacy LAPS.
- [Microsoft — LAPS concepts](https://learn.microsoft.com/en-us/windows-server/identity/laps/laps-concepts-overview): how often it runs and how it rotates.
- [Microsoft — LAPS technical reference](https://learn.microsoft.com/en-us/windows-server/identity/laps/laps-technical-reference): Active Directory attributes.
- [Microsoft — LAPS event log](https://learn.microsoft.com/en-us/windows-server/identity/laps/laps-management-event-log): events.
- [Consola Abierta — public lab](https://github.com/raycbn/consola-abierta/tree/main/labs/guides-2027): the scripts and tests behind this page.
