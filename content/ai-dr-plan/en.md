slug: review-ai-recovery-plan
title: Review a recovery plan written by an AI
h1: Your AI has written you a recovery plan. Check this before you sign it
description: A script that reviews the order, the times and the gaps of a recovery plan, whether an AI or a person wrote it. With an example and its limits.
deck: Plans written with AI read very well. That is the danger: an impossible order and an invented time sound just like real ones.
crumb: Recovery plan with AI
labels: Resilience & Recovery · AI for IT
topics: resilience-recovery ai-for-it it-operations
read: 4 min
date: 2026-12-30
summary: Ask for the plan as a table, run a script on it and find what a well-written text hides.
status: Script tested on Windows Server 2022 and 2025 with a sample plan
aside: Good for = Service recovery plans | Input = A CSV with seven columns | Audience = System administration · Continuity | Main risk = Signing times nobody has measured | Validation = Tested in a public lab
next: The missing figure | Try restoring Active Directory | /en/analysis/test-active-directory-restore/ | That gives you the first real time. || In full detail | Verifiable DR kit | /en/verifiable-dr-kit/ | Compares your AI’s report with the test data. || The same problem | Scripts written by an AI | /en/analysis/review-ai-powershell-script/ | What to check before you run them.
---
> **In short** Do not review the writing: review the data. Ask the AI to put the plan in a table, run the script on this page and go back to it with only the failures.

## What fails in these plans {#failures | What fails}
An AI does not know your servers. It fills what it does not know with something reasonable, and does not always say so.
- **The order.** It puts the application before the database it needs.
- **The sum.** Each service meets its target on its own, but nobody has added the wait for the earlier ones.
- **The times.** “Restore SQL Server: 45 minutes.” Who measured it?
- **The names.** “Owner: [to be confirmed]” stays like that until the day of the incident.
- **What is missing.** It depends on something that is not in the plan: DNS, a certificate or the network.

## Ask for the plan as a table {#ask | The table}
Copy this into your assistant, below the plan. Do not paste real server names if your company does not allow it:
```
Turn the plan into a CSV with these columns:
service,depends_on,step,restore_minutes,rto_minutes,owner,last_restore_test
- Separate several dependencies with a semicolon.
- Dates as 2026-12-30.
- If I did not give you a figure, leave the cell empty. Do not estimate it.
```
The last line is the important one: the empty cells are your to-do list.

## Run the script {#script | The script}
It only reads the file. It does not connect to anything.
```
# Read-only / Solo lectura. Checks the arithmetic and the gaps of a recovery plan kept as a CSV file.
# Columns: service, depends_on (separated by ;), step, restore_minutes, rto_minutes, owner, last_restore_test (yyyy-MM-dd)
param([Parameter(Mandatory)][string]$Path, [int]$MaxTestAgeDays = 365, [datetime]$Today = (Get-Date).Date)
$rows = @(Import-Csv -LiteralPath $Path); $by = @{}
function Out-Problem($service, $problem) { [pscustomobject]@{ Service = $service; Problem = $problem } }
foreach ($r in $rows) { if ($by[$r.service]) { Out-Problem $r.service 'Appears twice' }; $by[$r.service] = $r }
$finish = @{}
function Get-Finish($name, $trail) {
  if ($trail -contains $name) { return [double]::PositiveInfinity }
  if ($finish.ContainsKey($name)) { return $finish[$name] }
  $r = $by[$name]; [double]$start = 0
  foreach ($d in $r.depends_on -split ';' | ForEach-Object Trim | Where-Object { $_ -and $by[$_] }) { $start = [math]::Max($start, (Get-Finish $d ($trail + $name))) }
  $own = 0; $null = [int]::TryParse($r.restore_minutes, [ref]$own)
  $finish[$name] = $start + $own; $finish[$name]
}
foreach ($r in $rows) {
  $n = 0; $s = $r.service
  if (-not $r.owner -or $r.owner -match '^\W*(?:tbd|pending|pendiente|xxx|\?+|n/?a)\W*$|^\[') { Out-Problem $s 'No owner' }
  if (-not [int]::TryParse($r.restore_minutes, [ref]$n) -or $n -le 0) { Out-Problem $s 'No restore time' }
  foreach ($d in $r.depends_on -split ';' | ForEach-Object Trim | Where-Object { $_ }) {
    if (-not $by[$d]) { Out-Problem $s "Depends on '$d', which is not in the plan" }
    elseif ([int]$by[$d].step -ge [int]$r.step) { Out-Problem $s "Starts before or together with '$d', which it needs" }
  }
  $end = Get-Finish $s @()
  if ([double]::IsInfinity($end)) { Out-Problem $s 'Circular dependency' }
  elseif ([int]::TryParse($r.rto_minutes, [ref]$n) -and $end -gt $n) { Out-Problem $s "Back after $end min, with a target of $n" }
  elseif (-not $r.rto_minutes) { Out-Problem $s 'No target (RTO)' }
  $t = [datetime]::MinValue
  if (-not [datetime]::TryParseExact($r.last_restore_test, 'yyyy-MM-dd', [cultureinfo]::InvariantCulture, 'None', [ref]$t)) { Out-Problem $s 'Restore never tested, or no date' }
  elseif ($t -gt $Today) { Out-Problem $s 'Test date in the future' }
  elseif (($Today - $t).Days -gt $MaxTestAgeDays) { Out-Problem $s "Last tested $(($Today - $t).Days) days ago" }
}
```
With [our sample plan](https://github.com/raycbn/consola-abierta/blob/main/labs/guides-ops/dr-plan-sample.csv), six services that look right, it finds seven problems:
```
SQL Server   Last tested 576 days ago
ERP          No owner
ERP          Starts before or together with 'File server', which it needs
ERP          Back after 245 min, with a target of 180
File server  Restore never tested, or no date
Intranet     Depends on 'Reports', which is not in the plan
Intranet     Test date in the future
```
The fourth is the one you do not see by reading. The ERP takes 45 minutes, well below its 180. But it waits for the network, the directory and the file server: 245 in total.

## What the script cannot know {#human | What you check}
1. **Where does each time come from?** Without a test with a date, it is an opinion.
2. **Who can do it without you?** Give the plan to someone else and have them follow it out loud.
3. **Where is it kept?** If it is on the server that went down, there is no plan.
4. **Do the keys and licences work** at the recovery site?
5. **Who decides to activate it**, and from what time?
The script assumes that unrelated services are restored at the same time. If there are two of you, the real time will be longer.

## Afterwards {#next | Afterwards}
Go back to the AI with the list of failures and ask it to correct only that. Run the script again. When it comes out clean, [do a test](/en/analysis/disaster-recovery-test-design-measuring-service-recovery/) and replace the estimated times with measured ones.

## Sources and limits {#sources | Sources}
- [Consola Abierta: script, sample plan and test](https://github.com/raycbn/consola-abierta/tree/main/labs/guides-ops): `dr-plan-check.ps1` and `lab-plan.ps1`.
- [NIST SP 800-34](https://csrc.nist.gov/pubs/sp/800/34/r1/upd1/final): contingency planning guide, for what a script does not cover.
A clean result says the table is consistent. It does not say the plan works.
