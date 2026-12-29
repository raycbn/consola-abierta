-- Read-only / Solo lectura. Run it in every instance / Ejecútalo en cada instancia.
SELECT SERVERPROPERTY('ServerName') AS instance, SERVERPROPERTY('ProductVersion') AS build,
       SERVERPROPERTY('Edition') AS edition, SERVERPROPERTY('IsClustered') AS is_clustered, SERVERPROPERTY('IsHadrEnabled') AS always_on;
SELECT d.name, d.compatibility_level, d.recovery_model_desc, d.is_query_store_on, d.is_encrypted,
       (SELECT SUM(CAST(f.size AS bigint)) * 8 / 1024 FROM sys.master_files f WHERE f.database_id = d.database_id) AS size_mb,
       (SELECT MAX(b.backup_finish_date) FROM msdb.dbo.backupset b WHERE b.database_name = d.name AND b.type = 'D') AS last_full_backup
FROM sys.databases d WHERE d.database_id > 4 ORDER BY size_mb DESC;
SELECT s.name AS linked_server, s.product, s.provider FROM sys.servers s WHERE s.is_linked = 1;
SELECT j.name AS job, s.step_name, s.subsystem FROM msdb.dbo.sysjobs j JOIN msdb.dbo.sysjobsteps s ON s.job_id = j.job_id
WHERE s.subsystem IN ('SSIS', 'PowerShell', 'CmdExec', 'ActiveScripting');
