slug: fin-soporte-sql-server-2017
title: Fin de soporte de SQL Server 2017
h1: SQL Server 2017 se queda sin soporte el 12 de octubre de 2027: qué hacer con cada instancia
description: SQL Server 2017 deja de recibir parches el 12 de octubre de 2027. Consulta de inventario, destinos posibles y migración a 2025 probada en laboratorio.
deck: Mover los datos es lo fácil. Lo que retrasa estos proyectos es el sistema operativo de debajo y las aplicaciones de encima.
crumb: Fin de SQL Server 2017
labels: Systems & Infrastructure · IT Operations
topics: systems-infrastructure it-operations
read: 6 min
date: 2026-12-30
summary: Consulta de solo lectura para inventariar, tabla de destinos y una migración de 2017 a 2025 reproducida, con lo que no tiene vuelta atrás.
status: Consulta y migración probadas con SQL Server 2017 y 2025 en contenedores Linux
aside: Producto = SQL Server 2017 | Fecha límite = 12 de octubre de 2027 | Audiencia = Administración de sistemas y de bases de datos | Riesgo principal = Descubrir tarde que el servidor tampoco sirve | Validación = Migración reproducida en laboratorio público
next: El servidor de debajo | Windows Server 2016 sin soporte | /es/analisis/fin-soporte-windows-server-2016/ | Cuatro salidas y calculadora de coste. || Este mes | Parches de SQL Server | /es/parches-sql-server/ | Qué compilación necesita cada versión. || También en 2027 | Todas las fechas límite de Microsoft | /es/analisis/fechas-limite-microsoft-2027/ | Calendario con archivo para tu agenda.
---
> **En resumen** El [12 de octubre de 2027](https://learn.microsoft.com/en-us/lifecycle/products/sql-server-2017) termina el soporte y Microsoft no ha anunciado parches de pago para esta versión. El destino razonable es SQL Server 2022 o 2025. Si la instancia está sobre [Windows Server 2016](/es/analisis/fin-soporte-windows-server-2016/), tendrás que cambiar también el servidor para llegar a 2025.

## Qué pasa ese día {#date | Qué pasa}
La base de datos sigue funcionando. Lo que se acaba son los parches de seguridad y el soporte. Con SQL Server 2014 y 2016 Microsoft vende parches ampliados, pero [su página sobre ellos](https://learn.microsoft.com/en-us/sql/sql-server/end-of-support/sql-server-extended-security-updates) no incluye la versión 2017 a 30 de diciembre de 2026. Planifica como si no fueran a existir.

## Haz inventario {#inventory | Inventario}
Ejecuta esta consulta en cada instancia. Solo lee. Las columnas que más deciden son la edición, el tamaño y la fecha de la última copia completa.
```
-- Solo lectura. Ejecútalo en cada instancia.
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
Qué buscar en el resultado:
- **Sin copia completa reciente.** Arréglalo antes de tocar nada más.
- **Servidores vinculados.** Cada uno es otra máquina que hay que probar.
- **Trabajos con SSIS, PowerShell o CmdExec.** No viajan dentro de la base de datos.
- **Bases cifradas.** Necesitas llevar también el certificado, o no podrás restaurarlas.
- **Edición Web.** [No existe en SQL Server 2025](https://learn.microsoft.com/en-us/sql/database-engine/install-windows/supported-version-and-edition-upgrades-2025). Tendrás que cambiar de edición o quedarte en 2022.

## Elige destino {#target | Destinos}
| Destino | Cuándo encaja | Ojo con |
|---|---|---|
| SQL Server 2025 | Servidor nuevo y aplicación que lo admite | Pide [Windows Server 2019 o posterior](https://learn.microsoft.com/en-us/sql/sql-server/install/hardware-and-software-requirements-for-installing-sql-server-2025) |
| SQL Server 2022 | El fabricante aún no certifica 2025 | Menos años de soporte por delante |
| Azure SQL | Aplicaciones que ya van a la nube | Coste mensual y funciones que no existen allí |
| Apagarla | Nadie sabe quién la usa | Guarda una copia y prueba a restaurarla antes |
SQL Server 2025 admite actualizar encima desde 2017. Aun así, un servidor nuevo te deja el antiguo intacto mientras compruebas, y esa es la diferencia que importa si algo falla.

## La migración, probada {#lab | La migración}
Hemos creado una base en SQL Server 2017, la hemos copiado y la hemos restaurado en SQL Server 2025, las dos en contenedores Linux. Esto es lo que ocurrió:
- La restauración convirtió la base sola, de la versión interna 869 a la 998.
- **El nivel de compatibilidad se quedó en 140**, el de 2017. No sube solo.
- Al subirlo a 170, `DBCC CHECKDB` no encontró errores. También pudimos volver a 140.
- **SQL Server 2017 rechazó la copia hecha en 2025.** Una vez que los usuarios escriben en la nueva, no se vuelve restaurando.
Los comandos esenciales:
```
-- En la instancia de 2017
BACKUP DATABASE Pedidos TO DISK = 'D:\Copias\pedidos.bak' WITH CHECKSUM, COMPRESSION;

-- En la de 2025
RESTORE VERIFYONLY FROM DISK = 'D:\Copias\pedidos.bak' WITH CHECKSUM;
RESTORE DATABASE Pedidos FROM DISK = 'D:\Copias\pedidos.bak'
  WITH MOVE 'Pedidos' TO 'E:\Datos\Pedidos.mdf', MOVE 'Pedidos_log' TO 'F:\Log\Pedidos_log.ldf';
DBCC CHECKDB (Pedidos) WITH NO_INFOMSGS;

-- Más tarde, con las consultas ya medidas
ALTER DATABASE Pedidos SET QUERY_STORE = ON;
ALTER DATABASE Pedidos SET COMPATIBILITY_LEVEL = 170;
```
La prueba usó una base pequeña y sin carga. No dice nada del rendimiento de la tuya ni de la actualización encima en Windows.

## Un orden que funciona {#plan | Plan}
- **Primer trimestre:** inventario, responsable de cada base y respuesta por escrito de cada fabricante.
- **Segundo trimestre:** servidor nuevo y ensayo con una copia real. Mide cuánto tarda la restauración: es tu parada.
- **Tercer trimestre:** cambio por grupos, empezando por lo menos importante.
- **Antes de octubre:** lo que quede, aislado de la red general y con fecha y responsable.
Deja el nivel de compatibilidad en 140 durante el cambio. Así separas dos riesgos: primero la versión, y semanas después las consultas.

## Fuentes {#sources | Fuentes}
Leídas el 30 de diciembre de 2026.
- [Microsoft — SQL Server 2017](https://learn.microsoft.com/en-us/lifecycle/products/sql-server-2017): fin de soporte.
- [Microsoft — Extended Security Updates](https://learn.microsoft.com/en-us/sql/sql-server/end-of-support/sql-server-extended-security-updates): versiones con parches de pago.
- [Microsoft — SQL Server 2025 upgrades](https://learn.microsoft.com/en-us/sql/database-engine/install-windows/supported-version-and-edition-upgrades-2025): versiones y ediciones admitidas.
- [Microsoft — SQL Server 2025 requirements](https://learn.microsoft.com/en-us/sql/sql-server/install/hardware-and-software-requirements-for-installing-sql-server-2025): sistemas operativos.
- [Consola Abierta — laboratorio público](https://github.com/raycbn/consola-abierta/tree/main/labs/guides-2027): scripts y pruebas de esta página.
