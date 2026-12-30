slug: test-active-directory-restore
title: Test that Active Directory can be restored
h1: You have a backup of Active Directory. Have you tried restoring it?
description: How to know whether your domain backup works: date, shelf life and an isolated rehearsal with five checks and measured times. Read-only in production.
deck: A backup without a rehearsal is an assumption. The rehearsal runs on an isolated network, does not touch production and gives you the figure nobody has: how long it takes.
crumb: Restore Active Directory
labels: Resilience & Recovery · Systems & Infrastructure
topics: resilience-recovery systems-infrastructure it-operations
read: 5 min
date: 2026-12-30
summary: What to look at in your backups today, how to set up the rehearsal safely and the five checks that prove it worked.
status: Method rehearsed on a Samba domain · not tested with Microsoft domain controllers
aside: Product = Active Directory Domain Services | Shelf life = The deleted-object lifetime of your forest | Audience = System administration · Continuity | Main risk = Finding the failure on the day you need it | Validation = Partial, detailed in the text
next: The whole plan | Review the plan your AI writes | /en/analysis/review-ai-recovery-plan/ | A script that checks order, times and gaps. || Design the test | Measure the recovery | /en/analysis/disaster-recovery-test-design-measuring-service-recovery/ | Scope, RTO and evidence. || The accounts | Forgotten service accounts | /en/analysis/forgotten-service-accounts/ | What will break in a restore without you knowing.
---
> **In short** Look today at the date of the last backup and how long it is good for. Then restore one domain controller on a network with no way out, check five things and write down the time. Repeat every six months or [when you change version](/en/analysis/recovery-plan-after-migration/).

## Today, in five minutes {#today | Today}
Read-only. On a domain controller, as administrator:
```
# Last backup of each partition, according to the directory itself
repadmin /showbackup *

# How many days a backup is good for (empty: default value)
$path = "CN=Directory Service,CN=Windows NT,CN=Services,$((Get-ADRootDSE).configurationNamingContext)"
(Get-ADObject $path -Properties tombstoneLifetime).tombstoneLifetime
```
| Question | If the answer is bad |
|---|---|
| Is the date from this week? | The backup is failing or does not include system state |
| Is it older than that number of days? | [It is no longer good for a restore](https://support.microsoft.com/kb/216993). 180 days is usual, but read yours |
| Are two domain controllers backed up, in different places? | A single failure leaves you without a directory |
| Is there a copy that cannot be deleted from the domain? | Whoever gets in as administrator will delete the backups too |
| Do you know the restore mode (DSRM) password? | Without it you cannot get in. Keep it outside the domain |

## Which backup counts {#backup | The backup}
Microsoft asks for the [system state](https://learn.microsoft.com/en-us/windows-server/identity/ad-ds/manage/forest-recovery-guide/ad-forest-recovery-backing-up-system-state), with Windows Server Backup or with this command:
```
wbadmin start systemstatebackup -backuptarget:E:
```
A snapshot of the virtual machine is convenient, but do not make it your only backup.

## Set up the rehearsal safely {#rehearsal | The rehearsal}
> **Never on the production network** A restored domain controller believes it is the real one. If it sees the others, it may replicate old changes. Use an internal virtual network with no way out, and check the isolation before you turn it on.
1. Create the isolated network and a machine with the same version of Windows Server.
2. Start the clock.
3. Restore the system state in DSRM mode.
4. Start normally and run the five checks.
5. Stop the clock. That number goes into the plan.
6. Destroy the machine: it holds the passwords of the whole domain.

## The five checks {#checks | Checks}
| What | How |
|---|---|
| The domain answers | `dcdiag /test:sysvolcheck /test:advertising` |
| The people are there | Count users and groups and compare with the day of the backup |
| Groups keep their members | Pick three important groups and look at who is in them |
| Someone can sign in | Join a test machine or sign in with a known user |
| The policies are there | Open the SYSVOL folder and count the policies |
Also write down **what was lost**: everything that changed after the backup. It is the figure to show whoever decides how often you back up.

## Our rehearsal {#ours | Our rehearsal}
We created a domain with Samba, backed it up, deleted an organisational unit with three users and restored onto another server:
```
after the accident: 0 of 3 users
users back: 3 of 3
group: ana marta
Checked 3795 objects (0 errors)
```
A user created after the backup did not come back, as expected. It rehearses the method. It proves nothing about `wbadmin` or your domain controllers.

## What we have not tested {#limits | Limits}
- The restore with Microsoft’s tools. The `repadmin`, `wbadmin` and `dcdiag` commands come from its documentation.
- Recovering a whole forest, which has [its own guide](https://learn.microsoft.com/en-us/windows-server/identity/ad-ds/manage/forest-recovery-guide/ad-forest-recovery-guide) and more steps.

## Sources {#sources | Sources}
Read on 30 December 2026.
- [Microsoft: system state backup](https://learn.microsoft.com/en-us/windows-server/identity/ad-ds/manage/forest-recovery-guide/ad-forest-recovery-backing-up-system-state): what to include and with which command.
- [Microsoft: shelf life of an Active Directory backup](https://support.microsoft.com/kb/216993): why it expires.
- [Consola Abierta: lab](https://github.com/raycbn/consola-abierta/tree/main/labs/guides-ops): `ad-restore.sh`.
