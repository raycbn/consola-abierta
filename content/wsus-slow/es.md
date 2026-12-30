slug: mantenimiento-wsus-lento
title: WSUS lento o lleno: mantenimiento en orden
h1: WSUS va lento o se llena: qué mirar y en qué orden limpiarlo
description: Una comprobación de solo lectura, el orden de mantenimiento que indica Microsoft para WSUS y los ajustes de WsusPool. Probado en Windows Server 2022 y 2025.
deck: Casi siempre es lo mismo: actualizaciones sustituidas que nadie rechaza, una base de datos sin índices y un grupo de IIS con los valores de fábrica.
crumb: WSUS lento
labels: IT Operations · Systems & Infrastructure
topics: it-operations systems-infrastructure
read: 5 min
date: 2026-12-30
summary: Una foto del servidor en un minuto, los cinco pasos en su orden y los valores de IIS que recomienda Microsoft.
status: Comprobación, limpieza e índices probados en WSUS recién instalado, en Windows Server 2022 y 2025
aside: Producto = WSUS | Síntomas = Errores 0x80244022 y 0x8024401c, consola que se cuelga, disco lleno | Audiencia = Administración de sistemas | Riesgo principal = Limpiar en el orden equivocado en una jerarquía | Validación = Parcial, detallada en el texto
next: Y a medio plazo | Sustituir WSUS | /es/analisis/sustituir-wsus/ | Plazos reales y alternativas. || Un error concreto | Códigos de Windows Update | /es/errores-windows-update/ | Qué significa y qué mirar. || Inventario | Qué depende de tu WSUS | /es/recursos/inventario-wsus-powershell/ | Script de solo lectura.
---
> **En resumen** Pasa la comprobación. Después: copia de la base de datos, índices, reindexado, rechazar lo sustituido y limpieza, en ese orden. En una jerarquía, rechaza de arriba abajo y limpia de abajo arriba.

## Una foto en un minuto {#health | Comprobación}
En el servidor WSUS, como administrador y con Windows PowerShell 5.1. Solo lee. Las órdenes de WSUS [están bloqueadas en PowerShell 7](/es/analisis/tareas-programadas-powershell-7/).
```
# Read-only / Solo lectura. Run on the WSUS server as administrator. What usually makes WSUS slow, in one look.
$wsus = Get-WsusServer
$scope = New-Object Microsoft.UpdateServices.Administration.UpdateScope
Import-Module WebAdministration
$pool = 'IIS:\AppPools\WsusPool'; $s = $wsus.GetStatus(); $sync = $wsus.GetSubscription().GetLastSynchronizationInfo()
$clients = New-Object Microsoft.UpdateServices.Administration.ComputerTargetScope; $clients.ToLastReportedStatusTime = (Get-Date).AddDays(-30)
$drive = (Get-Item $wsus.GetConfiguration().LocalContentCachePath -ErrorAction SilentlyContinue).PSDrive
[pscustomobject]@{
  Updates = $s.UpdateCount; Declined = $s.DeclinedUpdateCount; ExpiredNotDeclined = $s.ExpiredUpdateCount
  Clients = $s.ComputerTargetCount; ClientsSilent30Days = $wsus.GetComputerTargetCount($clients)
  LastSync = $sync.EndTime; LastSyncResult = $sync.Result
  PoolState = (Get-WebAppPoolState WsusPool).Value; PoolQueue = (Get-Item $pool).queueLength
  PoolPrivateMemoryKB = (Get-ItemProperty $pool recycling.periodicrestart.privateMemory).Value
  FreeContentGB = if ($drive) { [math]::Round($drive.Free / 1GB, 1) }
}
```
| Si ves… | Mira |
|---|---|
| `PoolState` distinto de `Started` | El grupo de IIS se ha caído: por eso los clientes reciben el error 503 |
| `PoolQueue` en 1000 o un límite en `PoolPrivateMemoryKB` | Los valores de fábrica. En nuestras instalaciones nuevas, 1000 y 4.294.967 KB |
| `ExpiredNotDeclined` alto | Hace tiempo que nadie limpia |
| `ClientsSilent30Days` alto | Equipos que ya no existen o que no informan |

## El orden que indica Microsoft {#order | El orden}
Su [guía de mantenimiento](https://learn.microsoft.com/en-us/troubleshoot/mem/configmgr/update-management/wsus-maintenance-guide) lo pide una vez al mes, y sin sincronizar mientras tanto.
1. **Copia de seguridad** de la base de datos SUSDB.
2. **Dos índices**, una sola vez.
3. **Reindexar** la base de datos.
4. **Rechazar las actualizaciones sustituidas.**
5. **Limpiar el servidor.** Si has rechazado muchas, reindexa otra vez.
> **En una jerarquía, el orden cambia según el paso** Rechaza de arriba abajo, empezando por el servidor principal. Limpia y reindexa de abajo arriba, terminando un nivel antes de pasar al siguiente. En una réplica no se rechaza nada: lo hereda.

## Los índices {#indexes | Índices}
Con SQL Server Management Studio. Si usas la base de datos interna, el servidor es `\\.\pipe\MICROSOFT##WID\tsql\query`. Este script se puede lanzar dos veces sin error:
```
USE SUSDB;
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'nclLocalizedPropertyID')
  CREATE NONCLUSTERED INDEX nclLocalizedPropertyID ON dbo.tbLocalizedPropertyForRevision (LocalizedPropertyID);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'nclSupercededUpdateID')
  CREATE NONCLUSTERED INDEX nclSupercededUpdateID ON dbo.tbRevisionSupersedesUpdate (SupersededUpdateID);
```
El script de reindexado lo publica Microsoft en su guía.

## Rechazar lo sustituido {#decline | Rechazar}
Cuenta primero. [Por encima de 1.500](https://learn.microsoft.com/en-us/troubleshoot/mem/configmgr/update-management/wsus-maintenance-guide), Microsoft avisa de problemas en el servidor y en los clientes:
```
SELECT COUNT(UpdateID) FROM vwMinimalUpdate WHERE IsSuperseded = 1 AND Declined = 0;
```
Usa el script de esa misma guía, `Decline-SupersededUpdatesWithExclusionPeriod.ps1`, y lánzalo antes con `-SkipDecline`: dice cuántas rechazaría sin tocar nada. Deja un margen de 30 o 60 días para no rechazar algo que aún estás desplegando.

## La limpieza, paso a paso {#cleanup | Limpieza}
El asistente lo hace todo de una vez y, en un servidor abandonado, se queda sin tiempo. Por partes sabes cuál se atasca y puedes repetirla:
```
# Borra datos de WSUS. Haz antes la copia.
$wsus = Get-WsusServer
foreach ($step in 'DeclineExpiredUpdates', 'CleanupObsoleteUpdates', 'CompressUpdates', 'CleanupObsoleteComputers', 'CleanupUnneededContentFiles') {
  $p = @{ UpdateServer = $wsus; $step = $true }
  "$step -> $(Invoke-WsusServerCleanup @p)"
}
```
Si `CleanupObsoleteUpdates` falla por tiempo, repítela: avanza un poco en cada intento.

## Los ajustes de IIS {#iis | IIS}
En el Administrador de IIS, Grupos de aplicaciones, `WsusPool`, Configuración avanzada. Son [los valores de Microsoft](https://learn.microsoft.com/en-us/troubleshoot/mem/configmgr/update-management/windows-server-update-services-best-practices):
| Ajuste | Valor | De fábrica |
|---|---|---|
| Longitud de cola | 2000 | 1000 |
| Tiempo de inactividad (minutos) | 0 | 20 |
| Ping habilitado | False | True |
| Límite de memoria privada (KB) | 0, sin límite | Con límite |
| Intervalo regular (minutos) | 0 | 1740 |
Sin límite, WSUS puede usar mucha memoria: Microsoft habla de más de 24 GB mientras prepara la caché con 17.000 actualizaciones. Si el servidor hace más cosas, vigílalo.

## Lo que no hemos probado {#limits | Límites}
- Una base de datos grande y descuidada. Probamos los pasos en WSUS recién instalado, sin actualizaciones: demuestra que las órdenes funcionan, no cuánto tardan en el tuyo.
- Una jerarquía real, el script de rechazo de Microsoft ni SQL Server en otro servidor.

## Fuentes {#sources | Fuentes}
Leídas el 30 de diciembre de 2026.
- [Microsoft: guía completa de mantenimiento de WSUS](https://learn.microsoft.com/en-us/troubleshoot/mem/configmgr/update-management/wsus-maintenance-guide): orden, índices, scripts y jerarquías.
- [Microsoft: buenas prácticas de WSUS](https://learn.microsoft.com/en-us/troubleshoot/mem/configmgr/update-management/windows-server-update-services-best-practices): valores de WsusPool y memoria.
- [Consola Abierta: laboratorio](https://github.com/raycbn/consola-abierta/tree/main/labs/guides-ops): `lab-wsus.ps1`.
