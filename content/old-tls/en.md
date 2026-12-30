slug: audit-old-tls
title: Audit TLS 1.0 and 1.1 on Windows Server
h1: Who still uses TLS 1.0 or 1.1 on your servers, before you turn them off
description: How to turn on Schannel logging on Windows Server, a read-only report of the protocols in use and the order for turning off TLS 1.0 and 1.1.
deck: Turning them off means changing two values. Knowing who will be left out is the real work, and Windows can tell you.
crumb: Audit old TLS
labels: Systems & Infrastructure · Security
topics: systems-infrastructure it-operations
read: 4 min
date: 2026-12-30
summary: The event that records the protocol of each connection, a report that adds them up and how to close without cutting anyone off.
status: Settings, logging and report tested on Windows Server 2022 and 2025 with TLS 1.2 and 1.3 · TLS 1.0 connections not reproduced
aside: Product = Windows Server 2016 to 2025 | Log = Schannel event 36880 | Audience = System administration · Security | Main risk = .NET applications and old devices | Validation = Partial, detailed in the text
next: The same method | Who uses SMBv1 | /en/analysis/audit-smb1-windows-server/ | A log that gives the address of each machine. || And also | NTLM signing in May 2027 | /en/analysis/ntlm-signing-required-may-2027/ | The clients that will stop getting in. || In your scripts | Check whether they force TLS 1.0 | /en/review-powershell-script/ | In your browser, nothing is sent.
---
> **In short** First see whether they are already off. If not, turn on Schannel logging, wait a month, run the report and fix each client before you close.

## How each server stands {#report | The report}
Read-only, as administrator:
```
# Read-only / Solo lectura. Protocol settings, and who has negotiated TLS 1.0 or 1.1 (needs Schannel event logging on).
param([int]$Days = 7)
$root = 'HKLM:\SYSTEM\CurrentControlSet\Control\SecurityProviders\SCHANNEL'
foreach ($p in 'SSL 3.0', 'TLS 1.0', 'TLS 1.1', 'TLS 1.2', 'TLS 1.3') {
  foreach ($side in 'Server', 'Client') {
    $k = Get-ItemProperty "$root\Protocols\$p\$side" -ErrorAction SilentlyContinue
    [pscustomobject]@{ Kind = 'Setting'; Protocol = $p; Side = $side; Value = if ($null -eq $k.Enabled -and $null -eq $k.DisabledByDefault) { 'System default' } else { "Enabled=$($k.Enabled) DisabledByDefault=$($k.DisabledByDefault)" }; Count = $null; Process = $null }
  }
}
Get-WinEvent -FilterHashtable @{ LogName = 'System'; ProviderName = 'Schannel'; Id = 36880; StartTime = (Get-Date).AddDays(-$Days) } -ErrorAction SilentlyContinue |
  ForEach-Object { $x = @{}; ([xml]$_.ToXml()).Event.UserData.FirstChild.ChildNodes | ForEach-Object { $x[$_.LocalName] = $_.'#text' }; [pscustomobject]@{ P = $x.Protocol; S = $x.Type; I = $x.ProcessId } } |
  Group-Object P, S, I | ForEach-Object { $g = $_.Group[0]; [pscustomobject]@{ Kind = 'Used'; Protocol = $g.P; Side = $g.S; Value = $null; Count = $_.Count; Process = $g.I } }
```
The `Setting` rows say what is configured. `System default` means nobody has touched it and the Windows version decides. The `Used` rows say what has been negotiated, and only appear with logging on:
```
Kind Protocol Side   Count
Used TLS 1.2  client     3
Used TLS 1.2  server     2
Used TLS 1.3  client     2
```
**`server` is who connects to you; `client`, whom your server calls.** Both matter: a program of yours that talks to a bank counts too.

## Turn on logging {#log | Logging}
```
# Changes Schannel event logging. It asks for a restart.
Set-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\SecurityProviders\SCHANNEL' EventLogging 7 -Type DWord
```
7 also records the connections that succeed. Microsoft says [a restart is needed](https://learn.microsoft.com/en-us/windows-server/security/tls/tls-registry-settings). In the test it started recording without one, but do not count on it.
> **Mind the size** On a busy server it creates a huge number of events in the System log. Make that log bigger first, or turn it on for a few hours a day.
The event gives the protocol but not the client’s address. If TLS 1.0 appears on the `server` side, look for who connects at that time in the log of the application, the firewall or the load balancer.

## Fix before you close {#fix | Fix}
| Who | What it usually needs |
|---|---|
| Old .NET applications | [To use whatever the system decides](https://learn.microsoft.com/en-us/dotnet/framework/network-programming/tls), with .NET Framework 4.7 or later |
| PowerShell 5.1 scripts | Remove `SecurityProtocol = Tls`. [Look for it here](/en/review-powershell-script/) |
| SQL Server clients | Update the driver (ODBC, OLE DB or JDBC) |
| Printers, scanners and devices | Update the firmware or replace them |

## Close {#disable | Close}
Start with the `Server` side of a server that matters little:
```
# Changes the protocols. Save a copy of the key first.
$base = 'SYSTEM\CurrentControlSet\Control\SecurityProviders\SCHANNEL\Protocols'
reg export "HKLM\$base" C:\schannel.reg /y
foreach ($p in 'TLS 1.0', 'TLS 1.1') {
  $k = "HKLM:\$base\$p\Server"
  New-Item $k -Force | Out-Null
  Set-ItemProperty $k Enabled 0 -Type DWord
}
```
Restart the service that takes the connections or, better, the server. To go back, delete the two keys you created, import the copy and restart.
Do it in groups, and leave the `Client` side for last: it is the one that cuts your own calls to others.

## What we have not tested {#limits | Limits}
- A real TLS 1.0 or 1.1 connection. The test machines came with them off and we could not turn them back on without a restart.
- The effect on SQL Server ([check your version first](/en/analysis/sql-server-2017-end-of-support/)), Exchange or third-party applications.
- Programs that do not use Schannel, such as Java, OpenSSL or browsers: they do not appear in this log.

## Sources {#sources | Sources}
Read on 30 December 2026.
- [Microsoft: TLS registry settings](https://learn.microsoft.com/en-us/windows-server/security/tls/tls-registry-settings): protocols and event logging.
- [Microsoft: TLS in .NET Framework](https://learn.microsoft.com/en-us/dotnet/framework/network-programming/tls): what to change in applications.
- [Microsoft: deprecated features](https://learn.microsoft.com/en-us/windows/whats-new/deprecated-features): TLS 1.0 and 1.1, off by default in new Windows versions.
- [Consola Abierta: lab](https://github.com/raycbn/consola-abierta/tree/main/labs/guides-ops): `lab-tls.ps1`.
