slug: ews-exchange-online-april-2027
title: EWS switches off on 1 April 2027
h1: EWS switches off in Exchange Online on 1 April 2027: find the apps that will stop
description: Exchange Online ends EWS on 1 April 2027 with no extension. How to see which apps use it, keep them working until then and find it on your servers.
deck: Mailbox backups, meeting room panels, email signatures and old scripts often use EWS, and nobody remembers.
crumb: End of EWS
labels: Systems & Infrastructure · IT Operations
topics: systems-infrastructure it-operations automation-engineering
read: 6 min
date: 2026-12-30
summary: What stops and when, the report that names the apps, the allow list and a tested script that looks for EWS on your servers.
status: Search script tested on Windows Server 2022 and 2025 · the Exchange Online part was checked against Microsoft's pages and not tested
aside: Service = Exchange Online | Deadline = 1 April 2027 | Audience = Microsoft 365 and server administration | Main risk = A forgotten integration that stops reading mailboxes | Validation = Search tested in a public lab
next: Also in 2027 | Every Microsoft deadline | /en/analysis/microsoft-deadlines-2027/ | A calendar for servers, with a file for your diary. || One week later | Entra Connect Sync | /en/analysis/entra-connect-sync-april-2027/ | Two conditions that keep synchronisation running on 7 April. || Tool | Windows Server 2027 review | /en/2027-review/ | Looks for EWS and fifteen other things on each server and writes a report.
---
> **In short** On 1 April 2027 Exchange Online stops answering EWS for everyone, and nobody will be able to turn it back on. Until then it only works for apps on a list. Read the usage report, write down who owns each app and ask each vendor for its Microsoft Graph version.

## What happens and when {#dates | Dates}
| Date | What changes |
|---|---|
| October 2026 | Microsoft starts to turn EWS off in organisations that did not ask to keep it |
| 10 October 2026 | Turning it on is no longer enough: you also need [the list of allowed apps](https://mc.merill.net/message/MC1485116) |
| 1 April 2027 | [Final shutdown](https://techcommunity.microsoft.com/blog/exchange/exchange-online-ews-your-time-is-almost-up/4492361). Administrators lose the option to turn it on |
It is one of [seven Microsoft dates in 2027](/en/analysis/microsoft-deadlines-2027/) that stop something. This affects Exchange Online. An Exchange Server on your own servers keeps EWS. If you run a hybrid setup, check it anyway: some features between both sides can send EWS traffic to the cloud.

## Step 1: see who uses it {#report | Usage report}
In the Microsoft 365 admin center, open **Reports > Usage > Exchange > EWS usage** and choose 90 days. You will see an ID for each app. To learn which app it is, look it up in Entra, under **Enterprise applications**.
Ninety days do not cover everything. A job that runs once a year, such as a year-end close or an archive, may be missing. That is why you should also look on the servers.

## Step 2: look for it on your servers {#servers | On the servers}
This script looks for Microsoft's EWS library and for settings files or scripts that name EWS. It only reads and sends nothing. Add the folders where you install your own programs.
```
# Read-only. Finds programs and settings that use EWS.
# Add the folders of your own programs: -Path D:\Apps, E:\Scripts
param([string[]]$Path = @("$env:SystemDrive\inetpub", "$env:SystemDrive\Scripts"))
$all = @($Path) + $env:ProgramFiles + ${env:ProgramFiles(x86)} | Where-Object { $_ -and (Test-Path $_) } | Select-Object -Unique
# 1. Microsoft's EWS library
$all | ForEach-Object { Get-ChildItem $_ -Recurse -File -Filter 'Microsoft.Exchange.WebServices*.dll' -ErrorAction SilentlyContinue } | Select-Object FullName, LastWriteTime
# 2. Settings and scripts that name EWS
$Path | Where-Object { Test-Path $_ } | ForEach-Object {
  Get-ChildItem $_ -Recurse -File -Include *.config, *.ps1, *.psm1, *.json, *.xml, *.ini, *.vbs -ErrorAction SilentlyContinue
} | Where-Object {
  $_.Length -lt 5MB -and (Select-String -LiteralPath $_.FullName -Pattern 'EWS/Exchange\.asmx|Microsoft\.Exchange\.WebServices|full_access_as_app' -Quiet -ErrorAction SilentlyContinue)
} | Select-Object FullName, LastWriteTime
```
How to read the result:
- **A settings file or a script** is a strong hint: open it and see which server it connects to.
- **The library alone** does not prove use. In our tests it appeared inside Visual Studio, which ships with it.
- **No results** do not rule it out: a program can keep the address in its code or in a database.

## Step 3: keep it running until April {#allow | Allow list}
If an app needs EWS until April, it must meet two conditions: EWS turned on, and the app's ID on the list. First see where you stand:
```
Connect-ExchangeOnline
Get-OrganizationConfig | Format-List EwsEnabled
Get-OrganizationConfig -RetrieveEwsOperationAccessPolicy | Format-List EwsAllowedAppIDs
```
To set the list:
```
# This replaces the whole list: include the IDs that were already there.
Set-OrganizationConfig -EwsAllowedAppIDs "app-id-1,app-id-2"
```
Three details that cause trouble:
- [Writing the list erases the previous one](https://techcommunity.microsoft.com/blog/exchange/introducing-ewsallowedappids-preparing-final-phase-ews-retirement/4529471). There is no option to add a single app.
- The change can take up to 24 hours to apply.
- Microsoft filled in the list for some organisations in October, from 60 days of activity. Review it: apps that are rarely used may be missing.
We have not tested this part, because it needs a Microsoft 365 organisation. The commands come from the Microsoft pages linked above.

## Step 4: replace it {#replace | Replace it}
| What you have | What to do |
|---|---|
| A product you bought | Ask the vendor for the Microsoft Graph version and a date in writing |
| Your own application | Change the calls to Microsoft Graph. You will probably change permissions and sign-in too |
| A small script | See whether the Microsoft Graph PowerShell commands are enough |
| Something nobody recognises | Take it off the list on an announced date, before April, and see who calls |
The last row is the most useful test. Doing it in February, when you can still go back, is much better than finding out on 1 April. Allow for the delay of up to 24 hours when you go back.

## List to close the subject {#checklist | Final list}
- A 90-day usage report saved, and repeated in January, February and March.
- A name, an owner and a change date for each ID.
- The search run on servers with scheduled tasks and in-house applications.
- A shutdown test done before March.
- EWS turned off by you as soon as the list is empty.

## Sources {#sources | Sources}
Read on 30 December 2026.
- [Microsoft — Exchange Online EWS](https://techcommunity.microsoft.com/blog/exchange/exchange-online-ews-your-time-is-almost-up/4492361): dates and final shutdown.
- [Microsoft — EWSAllowedAppIDs](https://techcommunity.microsoft.com/blog/exchange/introducing-ewsallowedappids-preparing-final-phase-ews-retirement/4529471): commands and list format.
- [Message MC1485116](https://mc.merill.net/message/MC1485116): October 2026 changes, in a public copy of the message center.
- [Consola Abierta — public lab](https://github.com/raycbn/consola-abierta/tree/main/labs/guides-2027): the scripts and tests behind this page.
