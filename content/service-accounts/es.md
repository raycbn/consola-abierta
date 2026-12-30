slug: cuentas-servicio-olvidadas
title: Encontrar cuentas de servicio olvidadas
h1: Cuentas de servicio olvidadas: dónde se usan y cuáles puedes retirar
description: Dos scripts de solo lectura: dónde se usa cada cuenta de servicio en tus servidores y qué cuentas del dominio llevan años sin cambiar la contraseña.
deck: Nadie se atreve a tocarlas porque nadie sabe qué se rompería. Eso tiene solución: cruzar dónde se usan con cuándo entraron por última vez.
crumb: Cuentas de servicio
labels: Systems & Infrastructure · Security
topics: systems-infrastructure it-operations automation-engineering
read: 5 min
date: 2026-12-30
summary: Servicios, tareas y grupos de IIS por un lado; Active Directory por otro. Con el cruce, decides.
status: Uso local probado en Windows Server 2022 y 2025 · filtro de Active Directory probado en un dominio Samba
aside: Busca en = Servicios, tareas programadas, IIS y Active Directory | Datos sensibles = Nunca lee contraseñas | Audiencia = Administración de sistemas · Seguridad | Riesgo principal = Deshabilitar una cuenta que aún se usa | Validación = Parcial, detallada en el texto
next: También hay que rotar | LAPS sin rotar | /es/analisis/laps-contrasenas-sin-rotar/ | La contraseña local de cada equipo. || Quién entra sin firma | NTLM en mayo de 2027 | /es/analisis/firma-ntlm-obligatoria-mayo-2027/ | Muchas son cuentas de servicio. || Las tareas | Pasarlas a PowerShell 7 | /es/analisis/tareas-programadas-powershell-7/ | Con la cuenta que usa cada una.
---
> **En resumen** Pasa el primer script en todos los servidores: dice dónde se usa cada cuenta. Pasa el segundo en el dominio: dice cuáles son peligrosas o están paradas. Una cuenta parada y sin uso conocido se deshabilita, se espera un mes y se borra.

## Dónde se usa cada cuenta {#where | Dónde se usan}
Solo lee, como administrador. Mira servicios, [tareas programadas](/es/analisis/tareas-programadas-powershell-7/) y grupos de aplicaciones de IIS. De IIS lee el nombre de la cuenta, nunca la contraseña.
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
En la prueba creamos una cuenta y la pusimos en los tres sitios. La encontró en los tres:
```
Account          Type            Name
.\svc-lab        Service         LabSvc
SRV\svc-lab      IIS pool        LabPool
svc-lab          Scheduled task  \LabTask
```
Fíjate en que Windows escribe la misma cuenta de tres maneras. Quita lo que va antes de la barra antes de cruzar los datos.
Para muchos servidores:
```
Invoke-Command -ComputerName (Get-Content .\servidores.txt) -FilePath .\service-accounts.ps1 |
  Export-Csv .\uso.csv -NoTypeInformation -Encoding UTF8
```

## Cuáles son peligrosas o están paradas {#risk | Cuáles preocupan}
En un equipo del dominio. Solo lee y no necesita el módulo de Active Directory. Busca cuentas habilitadas con un SPN o con la contraseña sin caducidad, que es como suelen crearse las de servicio.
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
| Columna | Por qué importa |
|---|---|
| `Stale` | No ha entrado en 180 días, o nunca |
| `PasswordAgeDays` | Una contraseña de hace años la conocen personas que ya no están |
| `Spn` mayor que 0 | Cualquier usuario del dominio puede pedir un vale cifrado con ella e intentar adivinarla. Necesita una contraseña muy larga |
| `Privileged` | Está o estuvo en un grupo de administradores |
La fecha de último inicio se copia entre controladores con retraso, hasta unas dos semanas. Vale para «lleva meses parada», no para «entró ayer».

## Cruza y decide {#decide | Decidir}
| Se usa en algún servidor | Ha entrado hace poco | Qué hacer |
|---|---|---|
| Sí | Sí | Buscar un responsable. Cambiarla por una cuenta administrada (gMSA) si la aplicación lo admite |
| Sí | No | El servicio está parado o es de otro equipo. Pregunta |
| No | Sí | Se usa en un sitio que no miras: una aplicación, un aparato, un script. Búscalo en el registro de inicio de sesión |
| No | No | Candidata a retirar |

## Retírala sin sustos {#retire | Retirarla}
1. Escribe en la descripción de la cuenta la fecha y tu nombre.
2. Deshabilítala. No la borres ni cambies su contraseña: así volver atrás es un clic.
3. Espera un ciclo completo: un cierre de mes, y uno de trimestre si es de finanzas.
4. Si nadie se queja, bórrala. Si alguien se queja, ya tienes responsable.

## Lo que no ven los scripts {#limits | Límites}
- Cuentas escritas dentro de aplicaciones, cadenas de conexión, bases de datos, copias de seguridad, escáneres o equipos Linux.
- Si tu cuenta no puede ver un atributo, saldrá vacío. No significa que no exista.
- El filtro de Active Directory lo probamos en Samba, que devolvió las cuentas correctas y dejó fuera las deshabilitadas. El script entero no lo hemos pasado contra controladores de Microsoft.

## Fuentes {#sources | Fuentes}
Leídas el 30 de diciembre de 2026.
- [Microsoft: cuentas de servicio administradas de grupo](https://learn.microsoft.com/en-us/windows-server/identity/ad-ds/manage/group-managed-service-accounts/group-managed-service-accounts/group-managed-service-accounts-overview): el sustituto con contraseña automática.
- [Consola Abierta: laboratorio](https://github.com/raycbn/consola-abierta/tree/main/labs/guides-ops): `lab-accounts.ps1` y `accounts.sh`.
