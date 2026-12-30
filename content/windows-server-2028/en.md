slug: windows-server-2028-removed-features
title: Windows Server 2028: removed features
h1: What Windows Server 2028 removes and how to tell whether you use it today
description: WSUS, WINS, SMBv1, VBScript, WMIC and BIOS boot go away in Windows Server 2028. The full list, replacements and a tested read-only script.
deck: The final version is not out, but the removal list is already public. Checking a server takes a minute; removing a dependency can take a year.
crumb: Windows Server 2028
labels: Systems & Infrastructure · IT Operations
topics: systems-infrastructure it-operations
read: 5 min
date: 2026-12-29
summary: The list of removed and deprecated features, their replacements and a tested script that tells you which ones each server uses.
status: Script tested on Windows Server 2022 and 2025 · list reviewed against Microsoft Learn
aside: Product = Windows Server 2028 (preview) | Date = No release date in the documentation | Audience = System administration | Main risk = Old scripts that stop working | Validation = Script tested in a public lab
next: The removal everyone talks about | Replacing WSUS | /en/analysis/replace-wsus/ | Real deadlines, options and a phased plan. || Windows PowerShell 5.1 | Prepare PowerShell 7.6 | /en/analysis/powershell-7-6-enterprise-migration/ | Which version to install and how to take inventory. || Also in 2027 | Microsoft deadlines | /en/analysis/microsoft-deadlines-2027/ | A calendar for servers, with a file for your diary.
---
> **In short** Windows Server 2028 removes WSUS, WINS, SMBv1, VBScript, WMIC, BIOS boot and several remote access options. It also deprecates Windows PowerShell 5.1. Your current servers do not change. Run the script on this page now and turn what it finds into tasks with an owner.

## What is removed {#removed | What is removed}
This is [Microsoft's list](https://learn.microsoft.com/en-us/windows-server/get-started/removed-deprecated-features-windows-server) as read on 29 December 2026. Windows Server 2028 is still a preview, and the page itself warns that plans can change.
| Feature | What happens | Replacement |
|---|---|---|
| WSUS | The role can no longer be installed | Microsoft names none. See [the options](/en/analysis/replace-wsus/) |
| WINS | The role goes away | Name resolution through DNS |
| SMBv1 | No longer included | SMBv2 or SMBv3 on clients and devices |
| VBScript | It comes [off by default](https://techcommunity.microsoft.com/blog/windows-itpro-blog/vbscript-deprecation-frequently-asked-questions/4581478): scripts fail unless someone turns it on. It will be removed later | [PowerShell](/en/analysis/vbscript-wmic-powershell/) |
| WMIC | The `wmic` command goes away; WMI stays | PowerShell |
| BIOS boot | UEFI is required. Virtual machines must be generation 2 | A new machine with UEFI |
| DirectAccess | Removed | Always On VPN |
| PPTP and L2TP | Removed | IKEv2 or SSTP |
| Shielded virtual machines | Removed | Trusted VMs, if they meet your requirements |
| `at.exe` | Removed | `schtasks` |
| .NET Framework 3.5 | No longer in the box | Standalone installer |

## What is deprecated {#deprecated | Deprecated}
Deprecated means it is still there, but Microsoft plans to remove it later.
- **Windows PowerShell 5.1.** This is the change with the widest reach, because most scheduled tasks use it. Microsoft recommends testing scripts with PowerShell 7. The right version for servers today is [7.6 LTS](/en/analysis/powershell-7-6-enterprise-migration/).
- **WDS and its network boot.** If you deploy machines over PXE, list what depends on it.
- **BranchCache.**

## Check a server in a minute {#check | Checking}
The script only reads. It looks at installed roles, the boot mode and scheduled tasks. [Download Get-WindowsServer2028Readiness.ps1](/assets/resources/Get-WindowsServer2028Readiness.ps1)
```
# Windows PowerShell 5.1, as administrator
.\Get-WindowsServer2028Readiness.ps1 | Format-Table -AutoSize -Wrap

# Search your script folders too and save the result
.\Get-WindowsServer2028Readiness.ps1 -ScriptPath D:\Scripts |
  Export-Csv .\ws2028.csv -NoTypeInformation -Encoding UTF8
```
Look at the rows with status `In use`. This is a real extract from the test on Windows Server 2025, with dependencies put there on purpose:
```
Item                                    Change     Status  Detail
WINS                                    Removed    In use  Feature WINS is installed
VBScript (scheduled task)               Removed    In use  \LabVbs
Windows PowerShell 5.1 (scheduled task) Deprecated In use  \LabPs
WMIC (called from)                      Removed    In use  C:\lab-scripts\inv.cmd
Legacy BIOS boot                        Removed    Not in use  This server boots with UEFI
```

## What the script does not see {#blind | Blind spots}
- **Compiled programs** that call `wmic` or VBScript inside. Ask the vendor.
- **Clients that depend on the server**: an old device that only speaks SMBv1 or looks names up in WINS.
- **Logon and Group Policy scripts.** Pass the domain's SYSVOL folder to `-ScriptPath`.
- **Scripts that build the command name in pieces.** The search is plain text.
“Not found” means it does not appear where the script looks, not that you can delete anything.

## Where to start {#plan | Where to start}
1. **[SMBv1](/en/analysis/audit-smb1-windows-server/)**, because it is a risk today, not in 2028.
2. **VBScript and WMIC**, because they fail quietly: the task starts and does not do its job.
3. **Generation 1 virtual machines.** Do not convert them now: build them as generation 2 when they are due for renewal.
4. **WSUS**, without rushing. [It stays supported](/en/analysis/replace-wsus/) on Windows Server 2025 for its whole lifecycle.
If you are about to replace Windows Server 2016, this is the time to remove dependencies, not to copy them to the new server. Here is [how to decide server by server](/en/analysis/windows-server-2016-end-of-support/).

> **Many servers?** The [2027 review](/en/2027-review/) (€49) looks at all of them, sorts what expires and checks the plan your AI writes.

## Sources and limits {#sources | Sources}
- [Microsoft Learn — Features removed or no longer developed in Windows Server](https://learn.microsoft.com/en-us/windows-server/get-started/removed-deprecated-features-windows-server): full list and replacements.
- [Code and tests on GitHub](https://github.com/raycbn/consola-abierta/tree/main/labs/ws2028): the lab can be repeated.
Review: 29 December 2026. Script tested on Windows Server 2022 and 2025, not on 2016, 2019 or the 2028 preview.
