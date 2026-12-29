slug: windows-update-certificates-2027
title: Windows Update certificates in 2027
h1: Windows Update certificates expire in May and June 2027: which servers will stop getting patches
description: Windows Update certificates expire on 17 May and 19 June 2027. Which update each server needs, and what happens if you use WSUS.
deck: An up-to-date server has nothing to do. The one nobody has patched for months will lose the very channel it needs to catch up.
crumb: Windows Update certificates
labels: Systems & Infrastructure · IT Operations
topics: systems-infrastructure it-operations
read: 4 min
date: 2026-12-29
summary: A table by version, the WSUS exception, how to find servers that are behind and what to do if you are late.
status: Official documentation reviewed · check command tested on Windows Server 2022 and 2025
aside: Product = Windows Server and Windows client | Deadlines = 17 May and 19 June 2027 | Audience = System administration | Main risk = Forgotten servers that lose Windows Update | Validation = Official documentation reviewed
next: Also in 2027 | Every Microsoft deadline | /en/analysis/microsoft-deadlines-2027/ | A calendar for servers, with a file for your diary. || Also in May | NTLM signing required | /en/analysis/ntlm-signing-required-may-2027/ | A script finds the clients that will be shut out. || If you use WSUS | WSUS inventory | /en/resources/wsus-inventory-powershell/ | A read-only script to see machines and approvals.
---
> **In short** Servers that update straight from Windows Update need a minimum patch before the date for their version: 17 May 2027 for Windows Server 2016 and 2019, and 19 June for 2022 and 2025. Those that get patches from WSUS are not affected.

## What each version needs {#versions | By version}
Windows uses certificates to check that it is talking to a genuine Microsoft server. Some expire in 2027, and their replacements have already gone out with monthly updates. [This is the minimum](https://techcommunity.microsoft.com/blog/windows-itpro-blog/prepare-for-windows-update-certificate-rotation-in-2027/4562463) you need:
| Version | Minimum update | Before |
|---|---|---|
| Windows Server 2016 and 2019 | July 2026 security update | 17 May 2027 |
| Windows Server 2022 | July 2026 security update | 19 June 2027 |
| Windows Server 2025 and Windows 11 24H2 | September 2025 security update | 19 June 2027 |
| Other supported versions of Windows 11 and Windows 10 | July 2026 security update | 19 June 2027 |
| Windows 11 25H2 and later | None | — |
| Unsupported versions | Move to a supported version | They lose Windows Update |
Updates are cumulative: any later one also counts. Put as the number Windows shows, your server complies if it has this version or a higher one:
| Windows Server | Minimum version | Update |
|---|---|---|
| 2016 | `14393.9339` | KB5099535 |
| 2019 | `17763.9020` | KB5099538 |
| 2022 | `20348.5386` | KB5099540 |
| 2025 | `26100.6584` | KB5065426 |

Do not confuse them with [the Secure Boot certificates](/en/analysis/secure-boot-certificates-windows-server/), which live in the firmware and are updated separately.

## If you use WSUS or another tool {#wsus | If you use WSUS}
- **WSUS:** Microsoft says the change does not apply to devices that get their updates from it. Watch the exceptions: a server that does not apply the policy and goes straight to Windows Update is affected.
- **Third-party tools:** ask whether they use Windows Update underneath to detect or download. If they do, it counts as a direct connection.
- **Servers without internet access:** they do not use that channel, so they lose nothing.
To see where a server gets its patches from:
```
# Read-only. If UseWUServer is 1, it uses WSUS.
$path = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate'
Get-ItemProperty $path -ErrorAction SilentlyContinue | Select-Object WUServer
Get-ItemProperty "$path\AU" -ErrorAction SilentlyContinue | Select-Object UseWUServer
```

## Find the servers that are behind {#find | Finding them}
```
# Read-only. Exact version and date of the last installed patch.
$v = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion'
$p = Get-HotFix | Sort-Object InstalledOn -Descending | Select-Object -First 1
[pscustomobject]@{ Server = $env:COMPUTERNAME; Version = "$($v.CurrentBuild).$($v.UBR)"; Patch = $p.HotFixID; Date = $p.InstalledOn }
```
Compare `Version` with the table above. The numbers come from the [Windows Server history](https://learn.microsoft.com/windows/release-health/windows-server-release-info). The date of the last patch also tells you how long the server has gone without attention.
Look above all where nobody looks: virtual machine templates, servers that are switched off, backups restored for a test and the recovery site.
> **The case that hurts** In July 2027 you restore a one-year-old backup. The server starts, but it cannot reach Windows Update and is twelve months behind. Keep the latest cumulative update for each version at hand.

## If you are late {#late | If you are late}
It is not final. Download the cumulative update from the Microsoft Update Catalog, install it by hand or with your management tool, and the connection comes back.
Windows Server 2016 is different: [it loses support on 12 January](/en/analysis/windows-server-2016-end-of-support/), four months earlier. It will only keep getting patches with ESU.

> **Many servers?** The [2027 review](/en/2027-review/) (€49) looks at all of them, sorts what expires and checks the plan your AI writes.

## Sources and limits {#sources | Sources}
- [Microsoft — Windows Update certificate rotation in 2027](https://techcommunity.microsoft.com/blog/windows-itpro-blog/prepare-for-windows-update-certificate-rotation-in-2027/4562463): announcement of 8 October 2026.
- [Notice MC1491763](https://mc.merill.net/message/MC1491763): public copy of the Microsoft 365 message, with the table and the WSUS exception.
- [Microsoft — Windows Server release information](https://learn.microsoft.com/windows/release-health/windows-server-release-info): which update matches each number.
Review: 29 December 2026. The restored backup is an example, not a real incident.
