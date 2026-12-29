slug: ews-exchange-online-abril-2027
title: EWS se apaga el 1 de abril de 2027
h1: EWS se apaga en Exchange Online el 1 de abril de 2027: encuentra qué aplicaciones se pararán
description: Exchange Online corta EWS el 1 de abril de 2027 sin prórroga. Cómo ver qué aplicaciones lo usan, mantenerlas hasta entonces y buscarlo en tus servidores.
deck: Copias de seguridad de buzones, salas de reuniones, firmas de correo y scripts antiguos suelen usar EWS sin que nadie lo recuerde.
crumb: Fin de EWS
labels: Systems & Infrastructure · IT Operations
topics: systems-infrastructure it-operations automation-engineering
read: 6 min
date: 2026-12-30
summary: Qué se corta y cuándo, el informe que nombra las aplicaciones, la lista de permitidas y un script probado para buscar EWS en tus servidores.
status: Script de búsqueda probado en Windows Server 2022 y 2025 · la parte de Exchange Online, contrastada con Microsoft y sin probar
aside: Servicio = Exchange Online | Fecha límite = 1 de abril de 2027 | Audiencia = Administración de Microsoft 365 y de servidores | Riesgo principal = Una integración olvidada que deja de leer buzones | Validación = Búsqueda probada en laboratorio público
next: También en 2027 | Todas las fechas límite de Microsoft | /es/analisis/fechas-limite-microsoft-2027/ | Calendario para servidores, con archivo para tu agenda. || Una semana después | Entra Connect Sync | /es/analisis/entra-connect-sync-abril-2027/ | Dos condiciones para que la sincronización no se pare el 7 de abril. || Herramienta | Revisión 2027 de Windows Server | /es/revision-2027/ | Busca EWS y otras quince cosas en cada servidor y lo deja en un informe.
---
> **En resumen** El 1 de abril de 2027 Exchange Online deja de responder a EWS para todo el mundo y ya no se podrá reactivar. Hasta entonces solo funciona con las aplicaciones que estén en una lista. Mira el informe de uso, apunta el responsable de cada aplicación y pide a cada fabricante su versión con Microsoft Graph.

## Qué ocurre y cuándo {#dates | Fechas}
| Fecha | Qué cambia |
|---|---|
| Octubre de 2026 | Microsoft empieza a apagar EWS en las organizaciones que no pidieron conservarlo |
| 10 de octubre de 2026 | Activarlo ya no basta: hace falta también [la lista de aplicaciones permitidas](https://mc.merill.net/message/MC1485116) |
| 1 de abril de 2027 | [Apagado definitivo](https://techcommunity.microsoft.com/blog/exchange/exchange-online-ews-your-time-is-almost-up/4492361). El administrador pierde la opción de encenderlo |
Es una de [las siete fechas de Microsoft en 2027](/es/analisis/fechas-limite-microsoft-2027/) que paran algo. Afecta a Exchange Online. Un Exchange Server en tus propios servidores conserva EWS. Si tienes un entorno híbrido, revísalo igualmente: algunas funciones entre ambos lados pueden generar tráfico EWS hacia la nube.

## Paso 1: mira quién lo usa {#report | Informe de uso}
En el centro de administración de Microsoft 365, abre **Informes > Uso > Exchange > Uso de EWS** y elige 90 días. Verás el identificador de cada aplicación. Para saber cuál es, búscalo en Entra, en **Aplicaciones empresariales**.
Noventa días no cubren todo. Un proceso que se ejecuta una vez al año, como un cierre o un archivado, puede no aparecer. Por eso conviene mirar también en los servidores.

## Paso 2: búscalo en tus servidores {#servers | En los servidores}
Este script busca la biblioteca de EWS de Microsoft y los archivos de configuración o scripts que nombran EWS. Solo lee y no envía nada. Añade las carpetas donde instaláis vuestros programas.
```
# Solo lectura. Busca programas y configuraciones que usan EWS.
# Añade las carpetas de tus programas: -Path D:\Apps, E:\Scripts
param([string[]]$Path = @("$env:SystemDrive\inetpub", "$env:SystemDrive\Scripts"))
$all = @($Path) + $env:ProgramFiles + ${env:ProgramFiles(x86)} | Where-Object { $_ -and (Test-Path $_) } | Select-Object -Unique
# 1. La biblioteca EWS de Microsoft
$all | ForEach-Object { Get-ChildItem $_ -Recurse -File -Filter 'Microsoft.Exchange.WebServices*.dll' -ErrorAction SilentlyContinue } | Select-Object FullName, LastWriteTime
# 2. Configuraciones y scripts que nombran EWS
$Path | Where-Object { Test-Path $_ } | ForEach-Object {
  Get-ChildItem $_ -Recurse -File -Include *.config, *.ps1, *.psm1, *.json, *.xml, *.ini, *.vbs -ErrorAction SilentlyContinue
} | Where-Object {
  $_.Length -lt 5MB -and (Select-String -LiteralPath $_.FullName -Pattern 'EWS/Exchange\.asmx|Microsoft\.Exchange\.WebServices|full_access_as_app' -Quiet -ErrorAction SilentlyContinue)
} | Select-Object FullName, LastWriteTime
```
Cómo leer el resultado:
- **Un archivo de configuración o un script** es una pista fuerte: ábrelo y mira a qué servidor se conecta.
- **La biblioteca sola** no demuestra uso. En nuestras pruebas apareció dentro de Visual Studio, que la trae de serie.
- **Que no salga nada** no lo descarta: un programa puede llevar la dirección dentro de su código o en una base de datos.

## Paso 3: que no se pare antes de tiempo {#allow | Lista de permitidas}
Si una aplicación necesita EWS hasta abril, tiene que cumplir dos condiciones: EWS activado y su identificador en la lista. Mira primero cómo estás:
```
Connect-ExchangeOnline
Get-OrganizationConfig | Format-List EwsEnabled
Get-OrganizationConfig -RetrieveEwsOperationAccessPolicy | Format-List EwsAllowedAppIDs
```
Para fijar la lista:
```
# Sustituye la lista entera: incluye también los identificadores que ya estaban.
Set-OrganizationConfig -EwsAllowedAppIDs "id-aplicacion-1,id-aplicacion-2"
```
Tres detalles que causan problemas:
- [Escribir la lista borra la anterior](https://techcommunity.microsoft.com/blog/exchange/introducing-ewsallowedappids-preparing-final-phase-ews-retirement/4529471). No existe una opción para añadir una sola aplicación.
- El cambio puede tardar hasta 24 horas en aplicarse.
- Microsoft rellenó la lista de algunas organizaciones en octubre, a partir de 60 días de actividad. Revísala: lo que se usa poco puede faltar.
No lo hemos probado: hace falta una organización de Microsoft 365. Los comandos salen de las páginas de Microsoft enlazadas.

## Paso 4: sustitúyelo {#replace | Sustituirlo}
| Qué tienes | Qué hacer |
|---|---|
| Un producto comprado | Pide al fabricante la versión con Microsoft Graph y una fecha por escrito |
| Un desarrollo propio | Cambia las llamadas a Microsoft Graph. Suele obligar a cambiar permisos y autenticación |
| Un script pequeño | Mira si basta con los comandos de Microsoft Graph PowerShell |
| Algo que nadie reconoce | Quítalo de la lista en una fecha avisada, antes de abril, y espera a ver quién llama |
La última fila es la prueba más útil. Hacerla en febrero, con marcha atrás, es mucho mejor que descubrirlo el 1 de abril sin ella. Cuenta con el retraso de hasta 24 horas al volver atrás.

## Lista para cerrar el tema {#checklist | Lista final}
- Informe de uso de 90 días guardado y repetido en enero, febrero y marzo.
- Cada identificador con nombre, responsable y fecha de cambio.
- Búsqueda hecha en los servidores que ejecutan tareas programadas y aplicaciones propias.
- Prueba de apagado hecha antes de marzo.
- EWS desactivado por vosotros en cuanto la lista quede vacía.

## Fuentes {#sources | Fuentes}
Leídas el 30 de diciembre de 2026.
- [Microsoft — Exchange Online EWS](https://techcommunity.microsoft.com/blog/exchange/exchange-online-ews-your-time-is-almost-up/4492361): fechas y apagado definitivo.
- [Microsoft — EWSAllowedAppIDs](https://techcommunity.microsoft.com/blog/exchange/introducing-ewsallowedappids-preparing-final-phase-ews-retirement/4529471): comandos y formato de la lista.
- [Mensaje MC1485116](https://mc.merill.net/message/MC1485116): cambios de octubre de 2026, en una copia pública del centro de mensajes.
- [Consola Abierta — laboratorio público](https://github.com/raycbn/consola-abierta/tree/main/labs/guides-2027): scripts y pruebas de esta página.
