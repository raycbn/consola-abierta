slug: sql-server-2017-end-of-support
title: SQL Server 2017 end of support
h1: SQL Server 2017 support ends on 12 October 2027: what to do with each instance
description: SQL Server 2017 gets no patches after 12 October 2027. An inventory query, the possible targets and a move to 2025 reproduced in a lab.
deck: Moving the data is the easy part. These projects are delayed by the operating system underneath and the applications on top.
crumb: End of SQL Server 2017
labels: Systems & Infrastructure · IT Operations
topics: systems-infrastructure it-operations
read: 6 min
date: 2026-12-30
summary: A read-only inventory query, a table of targets and a reproduced move from 2017 to 2025, including what you cannot undo.
status: Query and move tested with SQL Server 2017 and 2025 in Linux containers
aside: Product = SQL Server 2017 | Deadline = 12 October 2027 | Audience = System and database administration | Main risk = Finding out late that the server is too old as well | Validation = Move reproduced in a public lab
next: The server underneath | Windows Server 2016 out of support | /en/analysis/windows-server-2016-end-of-support/ | Four ways out and a cost calculator. || This month | SQL Server patches | /en/sql-server-patches/ | Which build each version needs. || Also in 2027 | Every Microsoft deadline | /en/analysis/microsoft-deadlines-2027/ | A calendar with a file for your diary.
---
> **In short** Support ends on [12 October 2027](https://learn.microsoft.com/en-us/lifecycle/products/sql-server-2017), and Microsoft has not announced paid patches for this version. The sensible target is SQL Server 2022 or 2025. If the instance runs on [Windows Server 2016](/en/analysis/windows-server-2016-end-of-support/), you will also have to change the server to reach 2025.

## What happens that day {#date | What happens}
The database keeps working. What ends is security patches and support. Microsoft sells extended patches for SQL Server 2014 and 2016, but [its page about them](https://learn.microsoft.com/en-us/sql/sql-server/end-of-support/sql-server-extended-security-updates) does not include 2017 as of 30 December 2026. Plan as if they will not exist.

## Take inventory {#inventory | Inventory}
Run this query on each instance. It only reads. The columns that decide most are the edition, the size and the date of the last full backup.
```
-- Read-only. Run it in every instance.
SELECT SERVERPROPERTY('ServerName') AS instance, SERVERPROPERTY('ProductVersion') AS build,
       SERVERPROPERTY('Edition') AS edition, SERVERPROPERTY('IsClustered') AS is_clustered, SERVERPROPERTY('IsHadrEnabled') AS always_on;
SELECT d.name, d.compatibility_level, d.recovery_model_desc, d.is_query_store_on, d.is_encrypted,
       (SELECT SUM(CAST(f.size AS bigint)) * 8 / 1024 FROM sys.master_files f WHERE f.database_id = d.database_id) AS size_mb,
       (SELECT MAX(b.backup_finish_date) FROM msdb.dbo.backupset b WHERE b.database_name = d.name AND b.type = 'D') AS last_full_backup
FROM sys.databases d WHERE d.database_id > 4 ORDER BY size_mb DESC;
SELECT s.name AS linked_server, s.product, s.provider FROM sys.servers s WHERE s.is_linked = 1;
SELECT j.name AS job, s.step_name, s.subsystem FROM msdb.dbo.sysjobs j JOIN msdb.dbo.sysjobsteps s ON s.job_id = j.job_id
WHERE s.subsystem IN ('SSIS', 'PowerShell', 'CmdExec', 'ActiveScripting');
```
What to look for in the result:
- **No recent full backup.** Fix this before you touch anything else.
- **Linked servers.** Each one is another machine to test.
- **Jobs that use SSIS, PowerShell or CmdExec.** They do not travel inside the database.
- **Encrypted databases.** You must move the certificate too, or you will not be able to restore them.
- **Web edition.** [It does not exist in SQL Server 2025](https://learn.microsoft.com/en-us/sql/database-engine/install-windows/supported-version-and-edition-upgrades-2025). You will have to change edition or stay on 2022.

## Choose a target {#target | Targets}
| Target | When it fits | Watch out for |
|---|---|---|
| SQL Server 2025 | A new server and an application that supports it | It needs [Windows Server 2019 or later](https://learn.microsoft.com/en-us/sql/sql-server/install/hardware-and-software-requirements-for-installing-sql-server-2025) |
| SQL Server 2022 | The vendor does not certify 2025 yet | Fewer years of support ahead |
| Azure SQL | Applications that are already moving to the cloud | Monthly cost, and features that do not exist there |
| Switch it off | Nobody knows who uses it | Keep a backup, and test a restore first |
SQL Server 2025 supports an in-place upgrade from 2017. Even so, a new server leaves the old one untouched while you check, and that is the difference that matters if something fails.

## The move, tested {#lab | The move}
We created a database in SQL Server 2017, backed it up and restored it in SQL Server 2025, both in Linux containers. This is what happened:
- The restore converted the database by itself, from internal version 869 to 998.
- **The compatibility level stayed at 140**, the one for 2017. It does not go up by itself.
- After raising it to 170, `DBCC CHECKDB` found no errors. We could also go back to 140.
- **SQL Server 2017 refused the backup made in 2025.** Once users write to the new one, a restore will not take you back.
The essential commands:
```
-- On the 2017 instance
BACKUP DATABASE Orders TO DISK = 'D:\Backups\orders.bak' WITH CHECKSUM, COMPRESSION;

-- On the 2025 instance
RESTORE VERIFYONLY FROM DISK = 'D:\Backups\orders.bak' WITH CHECKSUM;
RESTORE DATABASE Orders FROM DISK = 'D:\Backups\orders.bak'
  WITH MOVE 'Orders' TO 'E:\Data\Orders.mdf', MOVE 'Orders_log' TO 'F:\Log\Orders_log.ldf';
DBCC CHECKDB (Orders) WITH NO_INFOMSGS;

-- Later, once you have measured your queries
ALTER DATABASE Orders SET QUERY_STORE = ON;
ALTER DATABASE Orders SET COMPATIBILITY_LEVEL = 170;
```
The test used a small database with no load. It says nothing about the performance of yours, or about an in-place upgrade on Windows.

## An order that works {#plan | Plan}
- **First quarter:** inventory, an owner for each database and a written answer from each vendor.
- **Second quarter:** a new server and a rehearsal with a real backup. Measure how long the restore takes: that is your downtime.
- **Third quarter:** change in groups, starting with the least important.
- **Before October:** whatever is left, cut off from the general network, with a date and an owner.
Leave the compatibility level at 140 during the change. This separates two risks: first the version and, weeks later, the queries.

## Sources {#sources | Sources}
Read on 30 December 2026.
- [Microsoft — SQL Server 2017](https://learn.microsoft.com/en-us/lifecycle/products/sql-server-2017): end of support.
- [Microsoft — Extended Security Updates](https://learn.microsoft.com/en-us/sql/sql-server/end-of-support/sql-server-extended-security-updates): versions with paid patches.
- [Microsoft — SQL Server 2025 upgrades](https://learn.microsoft.com/en-us/sql/database-engine/install-windows/supported-version-and-edition-upgrades-2025): supported versions and editions.
- [Microsoft — SQL Server 2025 requirements](https://learn.microsoft.com/en-us/sql/sql-server/install/hardware-and-software-requirements-for-installing-sql-server-2025): operating systems.
- [Consola Abierta — public lab](https://github.com/raycbn/consola-abierta/tree/main/labs/guides-2027): the scripts and tests behind this page.
