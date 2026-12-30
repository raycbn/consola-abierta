slug: review-ai-powershell-script
title: Review a PowerShell script written by an AI
h1: Before you run a script written by an AI: seven checks
description: Seven checks for a PowerShell script written by an AI, two automatic reviewers compared and an example that would wipe a drive.
deck: A script from an AI usually works first time. The question is what else it does, and what happens when something fails.
crumb: Scripts written by an AI
labels: AI for IT · Automation Engineering
topics: ai-for-it automation-engineering it-operations
read: 5 min
date: 2026-12-30
summary: Two scripts with typical faults, what each reviewer finds and what only you can see.
status: Examples run through both reviewers on Windows Server 2022 and 2025
aside: Good for = PowerShell, .cmd and .vbs | Time = Ten minutes per script | Audience = System administration | Main risk = A delete with an empty variable | Validation = Tested in a public lab
next: Do it now | Review a script in your browser | /en/review-powershell-script/ | Nothing is sent. || Inside your assistant | AI connector | /en/ai-connector/ | It runs this review before giving you the script. || What it suggests out of habit | VBScript and WMIC | /en/analysis/vbscript-wmic-powershell/ | Why they no longer work and what to use.
---
> **In short** Run it through [our reviewer](/en/review-powershell-script/) and through PSScriptAnalyzer: they find different things. Then read it with the seven questions and try it on a machine you can afford to lose.

## An example that looks good {#example | The example}
“Write me a script that deletes old logs and restarts IIS.” The result looks a lot like this:
```
# Cleans old logs and restarts the service / Borra registros antiguos y reinicia el servicio
param($LogPath, $Days = 30)
$ErrorActionPreference = "SilentlyContinue"
$os = Get-WmiObject Win32_OperatingSystem
Remove-Item "$LogPath\*" -Recurse -Force | Where-Object { $_.LastWriteTime -lt (Get-Date).AddDays(-$Days) }
Restart-Service W3SVC -Force
Write-Host "Done on $($os.CSName)"
```
It has four problems, and none gives an error when it runs:
1. **It deletes first and filters afterwards.** The `Where-Object` comes after the delete: it takes every file, not the old ones.
2. **If `$LogPath` is missing, the path is `\*`**: the root of the drive, with `-Recurse -Force`.
3. **It silences errors** from the second line. It would say `Done` whatever happens.
4. **It uses `Get-WmiObject`**, which [is not part of PowerShell 7](/en/analysis/scheduled-tasks-powershell-7/).

## Two reviewers, two views {#tools | The reviewers}
We ran that script and another one, which creates a service account, through both:
| Problem | PSScriptAnalyzer 1.25 | Our reviewer |
|---|---|---|
| Delete from a variable | No | **Yes** |
| Silenced errors | No | **Yes** |
| Restart of a service | No | **Yes** |
| Downloads code and runs it | Warns about `Invoke-Expression` | **Yes** |
| Written password | **Yes** | **Yes** |
| TLS 1.0 forced | No | **Yes** |
| `Get-WmiObject` | **Yes** | **Yes** |
| Style and good practice | **Yes** | No |
```
Install-Module PSScriptAnalyzer -Scope CurrentUser
Invoke-ScriptAnalyzer -Path .\script.ps1
```
**Neither of them saw the first problem**, the worst one: that it deletes before filtering. You only find that by reading.

## The seven questions {#questions | The questions}
1. **What does it change?** Look for `Remove-`, `Set-`, `Stop-`, `Restart-` and `New-`. If it says “read-only”, there should be none.
2. **What happens if a variable arrives empty?** Above all in paths and filters.
3. **Does it filter before it acts?** Read the pipeline from left to right.
4. **What happens if it fails halfway?** Can it be run twice?
5. **Does each command exist?** `Get-Command Name`. AIs sometimes invent a parameter that sounds right.
6. **Which account does it run as?** If it asks for domain administrator to read, something is wrong.
7. **Who will maintain it?** If you cannot explain it line by line, do not put it in a scheduled task.

## Try it like this {#try | The test}
```
# Shows what it would do without doing it, in the commands that support it
$WhatIfPreference = $true
.\script.ps1 -LogPath C:\Logs
$WhatIfPreference = $false
```
Not every command respects `-WhatIf`, and external programs never do. Then a test machine; then one server; finally, the rest.

## Ask for it better {#prompt | Ask better}
```
Write the script for Windows PowerShell 5.1 and PowerShell 7.
- First a version that only lists what it would touch.
- With $ErrorActionPreference = 'Stop' and without SilentlyContinue.
- Check that no mandatory parameter is empty.
- Support -WhatIf in everything that changes something.
- Say what you could not check.
```

## Sources and limits {#sources | Sources}
- [Microsoft: PSScriptAnalyzer](https://learn.microsoft.com/en-us/powershell/utility-modules/psscriptanalyzer/overview): rules and use.
- [Consola Abierta: examples and test](https://github.com/raycbn/consola-abierta/tree/main/labs/guides-ops): the `samples` folder and `lab-review.ps1`.
We wrote both scripts ourselves to bring common faults together. They do not measure how often a given AI gets it wrong.
