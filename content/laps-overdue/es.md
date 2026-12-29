slug: laps-contrasenas-sin-rotar
title: LAPS: contraseñas que no rotan
h1: LAPS instalado no significa LAPS funcionando: encuentra las contraseñas que no rotan
description: Script de solo lectura que lista los equipos sin contraseña LAPS o con la rotación vencida, sin leer ninguna contraseña. Causas y arreglos.
deck: Tener la directiva aplicada tranquiliza. Lo que demuestra que LAPS trabaja es que la fecha de caducidad de cada equipo siga en el futuro.
crumb: LAPS sin rotar
labels: Systems & Infrastructure · Security
topics: systems-infrastructure it-operations automation-engineering
read: 5 min
date: 2026-12-30
summary: Un script que lee solo las fechas, cómo interpretar cada estado, los eventos que explican el fallo y el paso desde el LAPS antiguo.
status: Búsqueda y reglas del script probadas contra un dominio Samba · comandos y registro de LAPS vistos en Windows Server 2022 y 2025 · sin probar en un dominio de Microsoft
aside: Producto = Windows LAPS y LAPS antiguo | Ámbito = Active Directory | Audiencia = Administración de sistemas · Seguridad | Riesgo principal = La misma contraseña local durante años | Validación = Parcial, detallada en el texto
next: Seguridad del dominio | Firma NTLM en mayo de 2027 | /es/analisis/firma-ntlm-obligatoria-mayo-2027/ | Encuentra los clientes que dejarán de entrar. || Mira tus servidores | Comprobador de versiones | /es/comprobador-versiones/ | Pega tu lista y ve qué le falta a cada uno. || Otra auditoría pendiente | Quién usa SMBv1 | /es/analisis/auditar-smb1-windows-server/ | Un registro que da la dirección de cada equipo.
---
> **En resumen** Cada equipo con LAPS guarda en Active Directory la fecha en la que toca cambiar su contraseña. Si esa fecha ya pasó, la rotación está rota. El script de esta página las revisa todas en un momento y no lee ninguna contraseña.

## Qué comprueba el script {#idea | La idea}
LAPS pone una contraseña distinta y temporal al administrador local de cada equipo. El equipo pregunta cada hora si le toca cambiarla. Cuando la cambia, guarda la nueva y [escribe la próxima fecha de caducidad](https://learn.microsoft.com/en-us/windows-server/identity/laps/laps-concepts-overview).
Por eso una fecha pasada en un equipo encendido es una señal clara. No depende de lo que diga la directiva.

## El script {#script | Script}
Ejecútalo en un equipo del dominio con PowerShell. No necesita el módulo de Active Directory.
```
# Solo lectura. Nunca lee una contraseña.
param([int]$ActiveDays = 30, [int]$GraceDays = 2)
$since = (Get-Date).AddDays(-$ActiveDays).ToFileTimeUtc()
$search = New-Object System.DirectoryServices.DirectorySearcher("(&(objectCategory=computer)(operatingSystem=Windows*)(!(userAccountControl:1.2.840.113556.1.4.803:=2))(!(userAccountControl:1.2.840.113556.1.4.803:=8192))(!(servicePrincipalName=MSClusterVirtualServer/*))(lastLogonTimestamp>=$since))")
$search.PageSize = 500
$null = $search.PropertiesToLoad.AddRange([string[]]('name', 'operatingSystem', 'msLAPS-PasswordExpirationTime', 'ms-Mcs-AdmPwdExpirationTime'))
$search.FindAll() | ForEach-Object {
  $p = $_.Properties
  $new = $p['mslaps-passwordexpirationtime']; $old = $p['ms-mcs-admpwdexpirationtime']
  $stamp = if ($new.Count) { $new[0] } elseif ($old.Count) { $old[0] }
  $expires = if ($stamp) { [datetime]::FromFileTimeUtc([long]$stamp) }
  [pscustomobject]@{
    Computer = [string]$p['name'][0]
    System   = [string]$p['operatingsystem'][0]
    Store    = if ($new.Count) { 'Windows LAPS' } elseif ($old.Count) { 'Legacy LAPS' } else { 'None' }
    Expires  = $expires
    Status   = if (-not $stamp) { 'NoPassword' } elseif ($expires -lt (Get-Date).ToUniversalTime().AddDays(-$GraceDays)) { 'Overdue' } else { 'OK' }
  }
} | Sort-Object Status, Computer
```
Mira los equipos Windows habilitados que han iniciado sesión en el dominio en los últimos 30 días. No incluye los controladores de dominio. Para ver solo los problemas:
```
.\laps-overdue.ps1 | Where-Object Status -ne 'OK' | Export-Csv .\laps.csv -NoTypeInformation
```
> **Guarda bien ese archivo** No lleva contraseñas, pero es la lista de tus equipos peor protegidos.

## Cómo leer el resultado {#read | Resultado}
| Estado | Significa | Primer paso |
|---|---|---|
| OK | La próxima rotación está en el futuro | Nada |
| Overdue | Tocaba cambiarla hace más de dos días | Mirar el registro de ese equipo |
| NoPassword | Nunca ha guardado una, o tu cuenta no puede ver la fecha | Comprobar permisos y directiva |
| Store = Legacy LAPS | Sigue con el LAPS antiguo | Planificar el cambio |
Si **todos** salen como NoPassword, sospecha antes de los permisos o de que falte ampliar el esquema que de los equipos.

## Averigua por qué falla {#why | Causas}
En el equipo afectado, como administrador:
```
Invoke-LapsPolicyProcessing
Get-WinEvent -LogName 'Microsoft-Windows-LAPS/Operational' -MaxEvents 20 |
  Format-Table TimeCreated, Id, Message -Wrap
```
El primer comando fuerza el proceso y puede cambiar la contraseña si ya le toca. En [el registro](https://learn.microsoft.com/en-us/windows-server/identity/laps/laps-management-event-log) busca estos eventos:
| Evento | Qué dice |
|---|---|
| 10004 | El proceso terminó bien |
| 10005 | El proceso falló, con un código de error |
| 10018 | Guardó la contraseña nueva en Active Directory |
| 10020 | Cambió la contraseña de la cuenta local |
Las causas habituales son que el equipo no tenga permiso para escribir su propia contraseña en esa unidad organizativa, que la directiva no le llegue, que no alcance un controlador de dominio o que nadie haya ampliado el esquema.

## Si aún tienes el LAPS antiguo {#legacy | LAPS antiguo}
[Microsoft lo da por obsoleto](https://learn.microsoft.com/en-us/windows-server/identity/laps/laps-overview) y las versiones nuevas de Windows bloquean su instalador. El sustituto viene dentro de Windows Server 2019, 2022 y 2025 desde la actualización de abril de 2023. Windows Server 2016 no aparece en su lista de sistemas compatibles: es otro motivo para [retirar esos servidores](/es/analisis/fin-soporte-windows-server-2016/).

## Qué hemos probado y qué no {#tested | Qué está probado}
- **Probado:** la búsqueda y las reglas de fechas, contra un dominio Samba con equipos correctos, vencidos, sin contraseña, apagados y deshabilitados.
- **Probado:** que los comandos y el registro de LAPS existen en Windows Server 2022 y 2025.
- **Sin probar:** el script completo contra controladores de dominio de Microsoft y una rotación real. Pruébalo primero con una unidad organizativa pequeña.

## Fuentes {#sources | Fuentes}
Leídas el 30 de diciembre de 2026.
- [Microsoft — Windows LAPS](https://learn.microsoft.com/en-us/windows-server/identity/laps/laps-overview): sistemas compatibles y estado del LAPS antiguo.
- [Microsoft — LAPS concepts](https://learn.microsoft.com/en-us/windows-server/identity/laps/laps-concepts-overview): cada cuánto se procesa y cómo rota.
- [Microsoft — LAPS technical reference](https://learn.microsoft.com/en-us/windows-server/identity/laps/laps-technical-reference): atributos de Active Directory.
- [Microsoft — LAPS event log](https://learn.microsoft.com/en-us/windows-server/identity/laps/laps-management-event-log): eventos.
- [Consola Abierta — laboratorio público](https://github.com/raycbn/consola-abierta/tree/main/labs/guides-2027): scripts y pruebas de esta página.
