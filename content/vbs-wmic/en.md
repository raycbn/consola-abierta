slug: vbscript-wmic-powershell
title: VBScript and WMIC: PowerShell equivalents
h1: VBScript and WMIC are going away: their PowerShell equivalent, checked
description: Table of WMIC and VBScript commands with their PowerShell equivalent, checked on Windows Server 2022 and 2025, and how to find the scripts affected.
deck: On Windows Server 2025, WMIC was already not installed in our test. VBScript is still there, but its days are numbered.
crumb: VBScript and WMIC
labels: Automation Engineering · Systems & Infrastructure
topics: automation-engineering systems-infrastructure it-operations
read: 5 min
date: 2026-12-30
summary: Where each one stands today, a table checked command by command and how to find the scripts that depend on them.
status: Equivalents checked on Windows Server 2022 and 2025
aside: Affects = .vbs and .cmd scripts, and programs that call wmic | First casualty = WMIC on Windows Server 2025 | Audience = System administration | Main risk = Tasks that fail silently | Validation = Tested in a public lab
next: The next step | Tasks to PowerShell 7 | /en/analysis/scheduled-tasks-powershell-7/ | The inventory and what changes. || The full list | What Windows Server 2028 removes | /en/analysis/windows-server-2028-removed-features/ | With a script that says what you use. || Check a script | Review before running | /en/review-powershell-script/ | It finds WMIC, VBScript and other risks.
---
> **In short** WMIC is already missing on new installations of Windows Server 2025. VBScript comes installed there, and Microsoft will turn it off by default in Windows Server 2028. Look for the scripts that use them today and change them with the table below. They are two of [the features being removed](/en/analysis/windows-server-2028-removed-features/).

## Where each one stands {#status | Status}
| | Windows Server 2022 | Windows Server 2025 | Later |
|---|---|---|---|
| WMIC | Installed | **Not installed** in our test; it could be added | [Microsoft has already removed it](https://learn.microsoft.com/en-us/windows/whats-new/deprecated-features) from Windows 11 24H2 and later |
| VBScript | Installed | Installed, as an optional feature | [Off by default](https://techcommunity.microsoft.com/blog/windows-itpro-blog/vbscript-deprecation-frequently-asked-questions/4581478) in Windows Server 2028; it will be removed later, with no date |
We saw the Windows Server 2025 state on GitHub’s machines. Check yours. Read-only:
```
Get-Command wmic -ErrorAction SilentlyContinue
Get-WindowsCapability -Online | Where-Object Name -match 'VBSCRIPT|WMIC'
```
Only the `wmic` command goes away. WMI, where it gets its data, stays, and PowerShell reads it.

## WMIC, command by command {#wmic | WMIC}
On Windows Server 2022, which has both, we checked that eight queries gave the same answer. These are they:
| WMIC | PowerShell |
|---|---|
| `wmic os get Caption` | `(Get-CimInstance Win32_OperatingSystem).Caption` |
| `wmic bios get SerialNumber` | `(Get-CimInstance Win32_BIOS).SerialNumber` |
| `wmic computersystem get Domain` | `(Get-CimInstance Win32_ComputerSystem).Domain` |
| `wmic cpu get NumberOfCores` | `(Get-CimInstance Win32_Processor).NumberOfCores` |
| `wmic logicaldisk where DeviceID="C:" get Size` | `(Get-CimInstance Win32_LogicalDisk -Filter "DeviceID='C:'").Size` |
| `wmic service where Name="wuauserv" get StartMode` | `(Get-CimInstance Win32_Service -Filter "Name='wuauserv'").StartMode` |
| `wmic process where Name="lsass.exe" get ProcessId` | `(Get-CimInstance Win32_Process -Filter "Name='lsass.exe'").ProcessId` |
| `wmic share where Name="C$" get Path` | `(Get-CimInstance Win32_Share -Filter "Name='C$'").Path` |
If a `.cmd` file needs the value, call PowerShell from it:
```
for /f "delims=" %%a in ('powershell -NoProfile -Command "(Get-CimInstance Win32_BIOS).SerialNumber"') do set SERIAL=%%a
```
Do not swap `wmic product` for `Win32_Product`: that query checks every installed program and may repair it. Read the `Uninstall` registry keys.

## VBScript, the usual things {#vbscript | VBScript}
We ran this group in both languages on Windows Server 2022 and 2025, with the same result:
| VBScript | PowerShell |
|---|---|
| `CreateObject("WScript.Network").ComputerName` | `$env:COMPUTERNAME` |
| `DateAdd("d", -7, Now)` | `(Get-Date).AddDays(-7)` |
| `sh.RegRead("HKLM\…\CurrentBuild")` | `Get-ItemPropertyValue 'HKLM:\…' CurrentBuild` |
| `sh.ExpandEnvironmentStrings("%SystemRoot%")` | `$env:SystemRoot` |
| `fso.CreateTextFile` and `WriteLine` | `Set-Content`, with `-Encoding` |
Do not translate a long script line by line. Write down what goes in and what comes out, write it again and compare both results with the same data.

## Find the ones that affect you {#find | Find them}
Read-only. Give it the domain’s SYSVOL folder too, where the sign-in scripts are:
```
$folders = 'C:\Scripts', 'D:\Tasks'
Get-ChildItem $folders -Recurse -File -Include *.vbs, *.cmd, *.bat, *.ps1 -ErrorAction SilentlyContinue |
  Where-Object { $_.Extension -eq '.vbs' -or (Select-String -LiteralPath $_.FullName -Pattern '\bwmic(\.exe)?\s|\b[cw]script(\.exe)?\s|\.vbs\b' -Quiet) } |
  Select-Object FullName, LastWriteTime
```
What you will not see this way are compiled programs that call `wmic` inside. Ask the vendor: installers, backup tools and monitoring agents are the usual suspects.
> **Windows uses VBScript too** `slmgr.vbs`, which activates licences, and `winrm.vbs` were still on Windows Server 2025. If you remove the feature to test, first check that you do not need them.

## If you run out of time {#stopgap | Stopgap}
On Windows Server 2025 you can put WMIC back. It is a patch: write down a date for removing it.
```
Add-WindowsCapability -Online -Name 'WMIC~~~~'
```
This changes the server and may need internet access. We have not tested it.

## Sources {#sources | Sources}
Read on 30 December 2026.
- [Microsoft: deprecated Windows features](https://learn.microsoft.com/en-us/windows/whats-new/deprecated-features): status of WMIC and VBScript.
- [Microsoft: questions about the end of VBScript](https://techcommunity.microsoft.com/blog/windows-itpro-blog/vbscript-deprecation-frequently-asked-questions/4581478): the three phases.
- [Consola Abierta: lab](https://github.com/raycbn/consola-abierta/tree/main/labs/guides-ops): `lab-vbs.ps1`.
