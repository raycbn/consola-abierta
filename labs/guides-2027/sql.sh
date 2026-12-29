#!/usr/bin/env bash
# A database made in SQL Server 2017 moves to 2025 by backup and restore, in containers.
set -euo pipefail
cd "$(dirname "$0")"; P="$(openssl rand -hex 16)aA1!"; mkdir -p /tmp/bk; chmod 777 /tmp/bk
for v in 2017 2025; do docker run -d --name s$v -e ACCEPT_EULA=Y -e MSSQL_SA_PASSWORD="$P" -v /tmp/bk:/bk mcr.microsoft.com/mssql/server:$v-latest >/dev/null; done
q() { local v=$1; shift; docker exec -i s$v bash -c 'S=$(ls /opt/mssql-tools*/bin/sqlcmd | tail -1); C=$([[ $S == *18* ]] && echo -C || true); exec $S $C -b -S localhost -U sa -P "$0" -W -s "|" "$@"' "$P" "$@"; }
for v in 2017 2025; do for _ in $(seq 60); do q $v -Q "select 1" >/dev/null 2>&1 && break; sleep 2; done; done
q 2017 -Q "SET NOCOUNT ON; SELECT @@VERSION; CREATE DATABASE Orders; ALTER DATABASE Orders SET RECOVERY SIMPLE;"
q 2017 -d Orders -Q "CREATE TABLE dbo.t(id int identity primary key, v varchar(20)); INSERT dbo.t(v) SELECT TOP 5000 'x' FROM sys.all_objects a CROSS JOIN sys.all_objects b;"
q 2017 -Q "BACKUP DATABASE Orders TO DISK='/bk/orders.bak' WITH CHECKSUM, COMPRESSION"
echo "== inventory script on 2017"; q 2017 < sql-2017.sql
sudo chmod 666 /tmp/bk/orders.bak
q 2025 -Q "RESTORE VERIFYONLY FROM DISK='/bk/orders.bak' WITH CHECKSUM; RESTORE DATABASE Orders FROM DISK='/bk/orders.bak' WITH MOVE 'Orders' TO '/var/opt/mssql/data/Orders.mdf', MOVE 'Orders_log' TO '/var/opt/mssql/data/Orders_log.ldf'" | grep -v 'running the upgrade step'
echo "== inventory script on 2025"; q 2025 < sql-2017.sql
one() { q 2025 -h -1 -Q "SET NOCOUNT ON; $1" | tr -d ' \r'; }
[ "$(one "SELECT compatibility_level FROM sys.databases WHERE name='Orders'")" = 140 ] && echo "PASS the level stays at 140 after the restore"
q 2025 -Q "ALTER DATABASE Orders SET QUERY_STORE = ON; ALTER DATABASE Orders SET COMPATIBILITY_LEVEL = 170; DBCC CHECKDB(Orders) WITH NO_INFOMSGS"
[ "$(one "SELECT compatibility_level FROM sys.databases WHERE name='Orders'")" = 170 ] && echo "PASS level 170 set and CHECKDB clean"
q 2025 -Q "ALTER DATABASE Orders SET COMPATIBILITY_LEVEL = 140"
[ "$(one "SELECT compatibility_level FROM sys.databases WHERE name='Orders'")" = 140 ] && echo "PASS the level goes back to 140"
[ "$(one "SELECT COUNT(*) FROM Orders.dbo.t")" = 5000 ] && echo "PASS 5000 rows"
q 2025 -Q "BACKUP DATABASE Orders TO DISK='/bk/back.bak'"; sudo chmod 666 /tmp/bk/back.bak
if q 2017 -Q "RESTORE DATABASE Orders2 FROM DISK='/bk/back.bak'" > /tmp/back 2>&1; then echo "FAIL 2017 accepted it"; exit 1; else tail -3 /tmp/back; echo "PASS 2017 refuses a 2025 backup: there is no way back"; fi
