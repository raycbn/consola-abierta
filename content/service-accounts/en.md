slug: forgotten-service-accounts
title: Find forgotten service accounts
h1: Forgotten service accounts: where they are used and which ones you can retire
description: Two read-only scripts: where each service account is used on your servers and which domain accounts have gone years without a password change.
deck: Nobody dares touch them because nobody knows what would break. There is a way out: match where they are used with when they last signed in.
crumb: Service accounts
labels: Systems & Infrastructure · Security
topics: systems-infrastructure it-operations automation-engineering
read: 5 min
date: 2026-12-30
summary: Services, tasks and IIS pools on one side; Active Directory on the other. Match them and decide.
status: Local use tested on Windows Server 2022 and 2025 · Active Directory filter tested on a Samba domain
aside: Looks in = Services, scheduled tasks, IIS and Active Directory | Sensitive data = Never reads passwords | Audience = System administration · Security | Main risk = Disabling an account still in use | Validation = Partial, detailed in the text
next: These need rotating too | LAPS not rotating | /en/analysis/laps-overdue-passwords/ | The local password of each machine. || Who signs in unsigned | NTLM in May 2027 | /en/analysis/ntlm-signing-required-may-2027/ | Many are service accounts. || The tasks | Move them to PowerShell 7 | /en/analysis/scheduled-tasks-powershell-7/ | With the account each one uses.
---
> **In short** Run the first script on every server: it says where each account is used. Run the second one in the domain: it says which are dangerous or idle. An idle account with no known use is disabled, left for a month and deleted.

## Where each account is used {#where | Where they are used}
Read-only, as administrator. It looks at services, [scheduled tasks](/en/analysis/scheduled-tasks-powershell-7/) and IIS application pools. From IIS it reads the account name, never the password.
```
# Read-only / Solo lectura. Where named accounts are used on this server: services, scheduled tasks and IIS application pools.
$builtin = '^(?:NT AUTHORITY|NT SERVICE|BUILTIN|IIS APPPOOL|Font Driver Host|Window Manager)\\|^(?:LocalSystem|SYSTEM|LOCAL SERVICE|NETWORK SERVICE|INTERACTIVE|Users|Usuarios|Administrators|Administradores|Authenticated Users|Everyone|S-1-5-(?:4|11|18|19|20|32-\d+))$|^$'
$out = New-Object System.Collections.Generic.List[object]
Get-CimInstance Win32_Service | Where-Object { "$($_.StartName)" -notmatch $builtin } | ForEach-Object { $out.Add([pscustomobject]@{ Server = $env:COMPUTERNAME; Account = $_.StartName; Type = 'Service'; Name = $_.Name; Active = $_.State -eq 'Running'; LastRun = $null }) }
Get-ScheduledTask | Where-Object { "$($_.Principal.UserId)" -notmatch $builtin -and $_.TaskPath -notlike '\Microsoft\*' } | ForEach-Object {
  $last = (Get-ScheduledTaskInfo $_).LastRunTime
  $out.Add([pscustomobject]@{ Server = $env:COMPUTERNAME; Account = $_.Principal.UserId; Type = 'Scheduled task'; Name = $_.TaskPath + $_.TaskName; Active = $_.State -ne 'Disabled'; LastRun = if ($last -and $last.Year -gt 2000) { $last } })
}
$config = "$env:SystemRoot\System32\inetsrv\config\applicationHost.config"
if (Test-Path $config) {
  # The account only; the password in this file is never read into the result.
  ([xml](Get-Content $config -Raw)).SelectNodes('//applicationPools/add[processModel/@userName]') | ForEach-Object { $out.Add([pscustomobject]@{ Server = $env:COMPUTERNAME; Account = $_.processModel.userName; Type = 'IIS pool'; Name = $_.name; Active = $_.autoStart -ne 'false'; LastRun = $null }) }
}
$out | Sort-Object Account, Type, Name
```
In the test we created an account and put it in all three places. It found it in all three:
```
Account          Type            Name
.\svc-lab        Service         LabSvc
SRV\svc-lab      IIS pool        LabPool
svc-lab          Scheduled task  \LabTask
```
Notice that Windows writes the same account in three ways. Take off what comes before the backslash before you match the data.
For many servers:
```
Invoke-Command -ComputerName (Get-Content .\servers.txt) -FilePath .\service-accounts.ps1 |
  Export-Csv .\use.csv -NoTypeInformation -Encoding UTF8
```

## Which are dangerous or idle {#risk | Which to worry about}
On a machine in the domain. Read-only, and it does not need the Active Directory module. It looks for enabled accounts with an SPN or a password that never expires, which is how service accounts are usually created.
```
# Read-only / Solo lectura. Accounts that look like service accounts and carry risk: an SPN or a password that never expires.
param([int]$StaleDays = 180)
$search = New-Object System.DirectoryServices.DirectorySearcher("(&(objectCategory=person)(objectClass=user)(!(userAccountControl:1.2.840.113556.1.4.803:=2))(!(sAMAccountName=krbtgt))(|(servicePrincipalName=*)(userAccountControl:1.2.840.113556.1.4.803:=65536)))")
$search.PageSize = 500
$null = $search.PropertiesToLoad.AddRange([string[]]('samaccountname', 'pwdlastset', 'lastlogontimestamp', 'serviceprincipalname', 'useraccountcontrol', 'admincount'))
$when = { param($v) if ($v.Count -and [long]$v[0] -gt 0) { [datetime]::FromFileTime([long]$v[0]) } }
$search.FindAll() | ForEach-Object {
  $p = $_.Properties; $last = & $when $p['lastlogontimestamp']; $set = & $when $p['pwdlastset']
  [pscustomobject]@{ Account = [string]$p['samaccountname'][0]; LastLogon = $last; Stale = -not $last -or $last -lt (Get-Date).AddDays(-$StaleDays); PasswordAgeDays = if ($set) { ((Get-Date) - $set).Days }; Spn = $p['serviceprincipalname'].Count; NeverExpires = [bool]([int]$p['useraccountcontrol'][0] -band 65536); Privileged = [bool]($p['admincount'].Count -and $p['admincount'][0] -eq 1) }
} | Sort-Object @{ e = 'Stale'; Descending = $true }, LastLogon
```
| Column | Why it matters |
|---|---|
| `Stale` | It has not signed in for 180 days, or ever |
| `PasswordAgeDays` | A password from years ago is known to people who have left |
| `Spn` above 0 | Any domain user can ask for a ticket encrypted with it and try to guess it. It needs a very long password |
| `Privileged` | It is or was in an administrators group |
The last sign-in date is copied between domain controllers with a delay of up to about two weeks. It is good for “idle for months”, not for “signed in yesterday”.

## Match and decide {#decide | Decide}
| Used on a server | Signed in recently | What to do |
|---|---|---|
| Yes | Yes | Find an owner. Change it to a managed account (gMSA) if the application supports it |
| Yes | No | The service is stopped or belongs to another team. Ask |
| No | Yes | It is used somewhere you are not looking: an application, a device, a script. Look for it in the sign-in log |
| No | No | Candidate for retirement |

## Retire it without surprises {#retire | Retire it}
1. Write the date and your name in the account description.
2. Disable it. Do not delete it or change its password: that way going back is one click.
3. Wait a full cycle: a month end, and a quarter end if it belongs to finance.
4. If nobody complains, delete it. If somebody does, you now have an owner.

## What the scripts do not see {#limits | Limits}
- Accounts written inside applications, connection strings, databases, backups, scanners or Linux machines.
- If your account cannot see an attribute, it will come out empty. That does not mean it does not exist.
- We tested the Active Directory filter on Samba, which returned the right accounts and left out the disabled ones. We have not run the whole script against Microsoft domain controllers.

## Sources {#sources | Sources}
Read on 30 December 2026.
- [Microsoft: group managed service accounts](https://learn.microsoft.com/en-us/windows-server/identity/ad-ds/manage/group-managed-service-accounts/group-managed-service-accounts/group-managed-service-accounts-overview): the replacement with an automatic password.
- [Consola Abierta: lab](https://github.com/raycbn/consola-abierta/tree/main/labs/guides-ops): `lab-accounts.ps1` and `accounts.sh`.
