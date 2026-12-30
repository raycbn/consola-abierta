slug: scheduled-tasks-powershell-7
title: Move scheduled tasks to PowerShell 7
h1: Move your scheduled tasks from Windows PowerShell 5.1 to PowerShell 7 without breaking them
description: Find the tasks that use Windows PowerShell 5.1, what in each script is not PowerShell 7, and the failure that still says 0. Tested on Windows Server.
deck: Replacing powershell.exe with pwsh.exe is the easy part. The hard part is noticing that the task has stopped doing its job.
crumb: Tasks to PowerShell 7
labels: Automation Engineering · IT Operations
topics: automation-engineering it-operations systems-infrastructure
read: 5 min
date: 2026-12-30
summary: An inventory of tasks, three differences we measured and the order for changing them with a way back.
status: Inventory and differences tested on Windows Server 2022 and 2025 with PowerShell 7.6.11
aside: Product = PowerShell 7.6 LTS | Replaces = Windows PowerShell 5.1 | Audience = System administration | Main risk = Tasks that fail and say 0 | Validation = Tested in a public lab
next: Before you start | Which version to install | /en/analysis/powershell-7-6-enterprise-migration/ | MSI, WSUS and a phased rollout. || Also going away | VBScript and WMIC | /en/analysis/vbscript-wmic-powershell/ | Their equivalents, checked one by one. || Before you run it | Review a script | /en/review-powershell-script/ | Retired commands and risks, in your browser.
---
> **In short** List the tasks that use `powershell.exe` with the script on this page. Change them one at a time, make the script really fail when it fails, and compare what it produces, not only the exit code.

## Why now {#why | Why}
Windows PowerShell 5.1 still works, but Microsoft [marks it as deprecated in Windows Server 2028](/en/analysis/windows-server-2028-removed-features/). There is no removal date. There is time to do it well, task by task.

## Find the tasks {#find | Inventory}
As administrator. Read-only. It skips Windows’ own tasks and looks in each script for what is not PowerShell 7.
```
# Read-only / Solo lectura. Scheduled tasks that start Windows PowerShell 5.1, and what in their script PowerShell 7 does not have.
param([string]$TaskPath = '\*')
$gone = 'Get-WmiObject|gwmi|Invoke-WmiMethod|Set-WmiInstance|Register-WmiEvent|(?:Get|Write|New|Clear)-EventLog|Register-ScheduledJob|Add-PSSnapin|New-WebServiceProxy|^\s*workflow\s|-Encoding\s+Byte|(?:Get|Start|Test)-DscConfiguration'
Get-ScheduledTask -TaskPath $TaskPath | Where-Object { $_.TaskPath -notlike '\Microsoft\*' } | ForEach-Object {
  $task = $_
  foreach ($a in $task.Actions | Where-Object { $_.Execute -match 'powershell(\.exe)?"?$' }) {
    $file = if ($a.Arguments -match '-f(?:ile)?\s+(?:"([^"]+)"|(\S+))') { [Environment]::ExpandEnvironmentVariables("$($Matches[1])$($Matches[2])") }
    $found = if ($file -and (Test-Path -LiteralPath $file)) { (Select-String -LiteralPath $file -Pattern $gone | ForEach-Object { "$($_.LineNumber): $($_.Matches[0].Value.Trim())" }) -join '; ' }
    [pscustomobject]@{
      Task = $task.TaskPath + $task.TaskName; State = $task.State; RunAs = $task.Principal.UserId; LastResult = (Get-ScheduledTaskInfo $task).LastTaskResult
      Script = if ($file) { $file } else { $a.Arguments }; NotIn7 = if ($found) { $found } elseif (-not $file) { 'Inline command: read it' } elseif (-not (Test-Path -LiteralPath $file)) { 'Script not readable from here' } else { '' }
    }
  }
}
```
In the test, a task with two old commands came out like this:
```
Task   : \LabOld
RunAs  : SYSTEM
Script : C:\lab\old.ps1
NotIn7 : 1: Get-WmiObject; 2: Get-EventLog
```
`Inline command` means that the task has the code written inside it, with no file. Read it by hand.

## Three differences we measured {#differences | Differences}
### 1. Get-WmiObject seems to work
Microsoft [removed it from PowerShell 7](https://learn.microsoft.com/en-us/powershell/scripting/whats-new/differences-from-windows-powershell). Even so, it answered in our test. PowerShell 7 opened a Windows PowerShell 5.1 session behind the scenes, called `WinPSCompatSession`, and asked it. [It is a documented feature](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_windows_powershell_compatibility).
It has two traps. The result is a copy without methods: `GetOwner()` is gone. And it depends on 5.1 still being installed, which is exactly what you want to move away from.
| Command | In PowerShell 7.6.11 | Use |
|---|---|---|
| `Get-WmiObject`, `Invoke-WmiMethod` | Through the hidden session | `Get-CimInstance`, `Invoke-CimMethod` |
| `Get-EventLog`, `Write-EventLog` | Through the hidden session | `Get-WinEvent` to read |
| `New-WebServiceProxy` | Through the hidden session | `Invoke-RestMethod` |
| `Register-ScheduledJob`, `Add-PSSnapin` | Does not exist | Scheduled tasks and modules |
| WSUS commands | Blocked on purpose | Leave them on 5.1 |
### 2. A task that fails can say 0
This happens in both versions, and it is what hides the other problems:
| The script… | 5.1 | 7 |
|---|---|---|
| Calls a command that does not exist | 0 | 0 |
| The same, with `$ErrorActionPreference = 'Stop'` | 1 | 1 |
| Has an error that does not stop it | 0 | 0 |
| Ends with `exit 3` | 3 | 3 |
### 3. Files come out with another encoding
`Out-File` writes UTF-16 on 5.1 and UTF-8 without a mark on 7. If another program reads that file, set the encoding with `-Encoding`.

## The change, task by task {#change | The change}
1. **Save the task** so you can go back: `Export-ScheduledTask -TaskName 'Report' | Set-Content .\Report.xml`.
2. **Make the script speak up.** Put `$ErrorActionPreference = 'Stop'` on the first line and try it while still on 5.1. Failures you already had will come out.
3. **Replace** what the inventory points out.
4. **Change the executable:**
```
# Changes the task. Keeps the account and the schedule.
$pwsh = 'C:\Program Files\PowerShell\7\pwsh.exe'
$new = New-ScheduledTaskAction -Execute $pwsh -Argument '-NoProfile -File "C:\Scripts\report.ps1"'
Set-ScheduledTask -TaskName 'Report' -Action $new
```
5. **Compare the result**, not the code: the file, the email or the rows it produces, against last week’s.
If the task uses an account with a saved password, `Set-ScheduledTask` may ask you for it again.

## To go back {#rollback | Going back}
```
Register-ScheduledTask -TaskName 'Report' -Xml (Get-Content .\Report.xml -Raw) -Force
```

## What we have not tested {#limits | Limits}
- Tasks with domain accounts or managed service accounts.
- Modules from other vendors. Ask whether they support PowerShell 7 before you change.
- Windows Server 2016 and 2019.

## Sources {#sources | Sources}
Read on 30 December 2026.
- [Microsoft: differences between Windows PowerShell and PowerShell 7](https://learn.microsoft.com/en-us/powershell/scripting/whats-new/differences-from-windows-powershell): modules and commands no longer included.
- [Microsoft: Windows PowerShell compatibility](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_windows_powershell_compatibility): the hidden session, its limits and the blocked modules.
- [Consola Abierta: lab](https://github.com/raycbn/consola-abierta/tree/main/labs/guides-ops): `lab-tasks.ps1` and `lab-gone.ps1`.
