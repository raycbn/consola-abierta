slug: ntlm-signing-required-may-2027
title: NTLM signing required in May 2027
h1: Windows Server will require NTLM signing in May 2027: how to find what will stop working
description: In May 2027 Windows Server will reject NTLM clients that do not sign. A read-only script, tested on 2022 and 2025, to find them, and a plan to switch.
deck: Your servers already record every connection that will fail. The catch is that the log shows it just like the good ones and keeps very little history.
crumb: NTLM signing
labels: Systems & Infrastructure · Security
topics: systems-infrastructure it-operations automation-engineering
read: 6 min
date: 2026-12-29
summary: What changes in May 2027, a tested script that lists clients without signing and how to turn enforcement on calmly.
status: Script tested on Windows Server 2022 and 2025 · the rest reviewed against official documentation
aside: Product = Windows Server 2016 to 2025 | Deadline = May 2027, no exact day | Audience = System administration · Security | Main risk = Automation tools and old devices that do not sign | Validation = Script tested in a public lab
next: Also in 2027 | Every Microsoft deadline | /en/analysis/microsoft-deadlines-2027/ | A calendar for servers, with a file for your diary. || Next version | What Windows Server 2028 removes | /en/analysis/windows-server-2028-removed-features/ | A script tells you what you use from that list today. || Before you change | DR checklist | /en/resources/dr-checklist/ | So that a security change does not break recovery.
---
> **In short** Since 10 November 2026, updated Windows clients offer NTLM signing. In May 2027 servers will require it and reject anyone who does not offer it. Find those clients today with the script on this page, fix them, and turn enforcement on server by server before Microsoft does.

## What changes and when {#change | What changes}
This is Microsoft's response to CVE-2026-118737, delivered [in two phases](https://support.microsoft.com/help/5135557):
| Phase | Date | Clients | Servers |
|---|---|---|---|
| 1 | 10 November 2026 | Updated Windows devices offer signing on every non-anonymous connection | Accept clients with and without signing |
| 2 | May 2027 | The same | Require signing. A client that does not offer it is turned away |
Microsoft gives no exact day in May. Windows Server 2016, 2019, 2022 and 2025 are affected. Anonymous and guest connections are exempt, and Kerberos does not change.
An up-to-date Windows machine should not give you trouble. The other things that authenticate with NTLM will: scanners that save to a share, storage arrays, proxies, old applications and automation tools.

## Find the clients that do not sign {#find | Finding them}
Windows Server 2019 and later record each authentication in the `Microsoft-Windows-NTLM/Operational` log, as events 4022 and 4023. There is a trap: good and bad connections can appear at the same level. You have to look at the bits of the connection, not at the warning icon.
This script does that for you. It only reads, sends nothing and groups by client. [Download Get-UnsignedNtlmClient.ps1](/assets/resources/Get-UnsignedNtlmClient.ps1)
```
# On each server, as administrator
.\Get-UnsignedNtlmClient.ps1 -Days 30 | Format-Table -AutoSize

# Including the clients that already sign, to a file
.\Get-UnsignedNtlmClient.ps1 -Days 30 -All | Export-Csv .\ntlm.csv -NoTypeInformation -Encoding UTF8
```
It reads the event fields rather than the text, so the language of the server does not matter. The file holds user names and IP addresses: treat it as sensitive.

## What we saw when testing it {#lab | What we saw}
We ran it on 29 December 2026 on Windows Server 2022 (20348.6019) and 2025 (26100.34034), on public GitHub machines. Their logs already held the connections of whoever prepared them, and the result teaches more than a made-up example:
| Who connected | Process | Flags | Signing |
|---|---|---|---|
| The tool that built the image, over WinRM | `svchost (WinRM)` | `0xa08a8205` | No |
| Windows PowerShell remoting, over WinRM | `svchost (WinRM)` | `0xe2888235` | Yes |
| A local `net use` | `SYSTEM` | `0xe2888215` | Yes |
Same server and same service, opposite results depending on the client. On Windows Server 2022, 268 of the events came from clients without signing. **If you manage servers over WinRM with a non-Windows tool that uses NTLM, check it first.**
We then turned on the signing requirement on the server, and the client that signed still got in. We did not test what a rejected client sees, nor Windows Server 2016 and 2019, nor a real domain.

## Two limits of the log {#limits | Limits}
- **It keeps very little.** On both machines the log was capped at 1 MB, fewer than 300 events. On a file server in normal use that can be minutes. The script warns you when the history is shorter than the period you asked for.
- **Windows Server 2016 does not have these events.** It can sign, but it will not tell you who does not. That system also [loses support on 12 January](/en/analysis/windows-server-2016-end-of-support/).
To enlarge the log to 64 MB, run this on each server. It is a change, so take it through your usual process:
```
wevtutil sl Microsoft-Windows-NTLM/Operational /ms:67108864
```
Let it collect data for at least one full month, so that month-end jobs and monthly backups are included.

## What to do with each client {#fix | What to do}
1. **See whether it can use Kerberos.** That is the good way out. Often it is enough to connect by server name instead of IP address.
2. **Update the program or device.** Ask the vendor about compatibility with NTLM signing.
3. **Change the method.** Automation over WinRM can use Kerberos or a certificate.
4. **If there is no fix, isolate it.** Move it to a server with an owner and a retirement date.
Microsoft also acknowledges [a known issue](https://support.microsoft.com/help/5135557): after the November update, some authentication proxies and single sign-on systems fail because they do not implement NTLM properly. `ClientAllowUnsignedNtlm`, on the client, exists for that. It is a temporary patch, not a solution.

## Turn enforcement on before Microsoft does {#enforce | Turning it on}
Once a server has gone a month without unsigned clients, turn it on yourself. That way you choose the day and the order:
```
# Require signing. No restart needed.
$path = 'HKLM:\SYSTEM\CurrentControlSet\Control\Lsa\MSV1_0'
Set-ItemProperty $path -Name ServerRequireNtlmSign -Value 1 -Type DWord

# Go back
Set-ItemProperty $path -Name ServerRequireNtlmSign -Value 0 -Type DWord
```
Start with a server that is not critical. A rejected client gets error `0x80090302`, and the server records it in event 4023. Do not count on going back forever: Microsoft warns that it may remove these values.
> **Do not forget the recovery site** Replica servers and backup job accounts authenticate too. Check that they work with signing required before you need them.

> **Many servers?** The [2027 review](/en/2027-review/) (€49) looks at all of them, sorts what expires and checks the plan your AI writes.

## Sources and limits {#sources | Sources}
- [Microsoft — NTLM signing security improvements](https://support.microsoft.com/help/5135557): phases, events, registry values and known issue.
- [Code and tests on GitHub](https://github.com/raycbn/consola-abierta/tree/main/labs/ws2028): the lab can be repeated.
Review: 29 December 2026. Script tested on Windows Server 2022 and 2025. The log size change was not run in the lab.
