slug: auditar-tls-antiguo
title: Auditar TLS 1.0 y 1.1 en Windows Server
h1: Quién usa todavía TLS 1.0 o 1.1 en tus servidores, antes de desactivarlos
description: Cómo encender el registro de Schannel en Windows Server, un informe de solo lectura con los protocolos usados y el orden para desactivar TLS 1.0 y 1.1.
deck: Desactivarlos es cambiar dos valores. Saber quién se quedará fuera es el trabajo de verdad, y Windows puede decírtelo.
crumb: Auditar TLS antiguo
labels: Systems & Infrastructure · Security
topics: systems-infrastructure it-operations
read: 4 min
date: 2026-12-30
summary: El evento que apunta el protocolo de cada conexión, un informe que los suma y cómo cerrar sin cortar a nadie.
status: Ajustes, registro e informe probados en Windows Server 2022 y 2025 con TLS 1.2 y 1.3 · conexiones con TLS 1.0 sin reproducir
aside: Producto = Windows Server 2016 a 2025 | Registro = Evento 36880 de Schannel | Audiencia = Administración de sistemas · Seguridad | Riesgo principal = Aplicaciones .NET y aparatos antiguos | Validación = Parcial, detallada en el texto
next: El mismo método | Quién usa SMBv1 | /es/analisis/auditar-smb1-windows-server/ | Un registro que da la dirección de cada equipo. || Y también | Firma NTLM en mayo de 2027 | /es/analisis/firma-ntlm-obligatoria-mayo-2027/ | Los clientes que dejarán de entrar. || En tus scripts | Revisa si fuerzan TLS 1.0 | /es/revisar-script-powershell/ | En tu navegador, sin enviar nada.
---
> **En resumen** Mira primero si ya están desactivados. Si no lo están, enciende el registro de Schannel, espera un mes, saca el informe y arregla a cada cliente antes de cerrar.

## Cómo está cada servidor {#report | El informe}
Solo lee, como administrador:
```
# Read-only / Solo lectura. Protocol settings, and who has negotiated TLS 1.0 or 1.1 (needs Schannel event logging on).
param([int]$Days = 7)
$root = 'HKLM:\SYSTEM\CurrentControlSet\Control\SecurityProviders\SCHANNEL'
foreach ($p in 'SSL 3.0', 'TLS 1.0', 'TLS 1.1', 'TLS 1.2', 'TLS 1.3') {
  foreach ($side in 'Server', 'Client') {
    $k = Get-ItemProperty "$root\Protocols\$p\$side" -ErrorAction SilentlyContinue
    [pscustomobject]@{ Kind = 'Setting'; Protocol = $p; Side = $side; Value = if ($null -eq $k.Enabled -and $null -eq $k.DisabledByDefault) { 'System default' } else { "Enabled=$($k.Enabled) DisabledByDefault=$($k.DisabledByDefault)" }; Count = $null; Process = $null }
  }
}
Get-WinEvent -FilterHashtable @{ LogName = 'System'; ProviderName = 'Schannel'; Id = 36880; StartTime = (Get-Date).AddDays(-$Days) } -ErrorAction SilentlyContinue |
  ForEach-Object { $x = @{}; ([xml]$_.ToXml()).Event.UserData.FirstChild.ChildNodes | ForEach-Object { $x[$_.LocalName] = $_.'#text' }; [pscustomobject]@{ P = $x.Protocol; S = $x.Type; I = $x.ProcessId } } |
  Group-Object P, S, I | ForEach-Object { $g = $_.Group[0]; [pscustomobject]@{ Kind = 'Used'; Protocol = $g.P; Side = $g.S; Value = $null; Count = $_.Count; Process = $g.I } }
```
Las filas `Setting` dicen qué hay configurado. `System default` significa que nadie lo ha tocado y manda la versión de Windows. Las filas `Used` dicen qué se ha negociado, y solo salen con el registro encendido:
```
Kind Protocol Side   Count
Used TLS 1.2  client     3
Used TLS 1.2  server     2
Used TLS 1.3  client     2
```
**`server` son los que se conectan a ti; `client`, a quién llama tu servidor.** Los dos importan: un programa tuyo que habla con un banco también cuenta.

## Enciende el registro {#log | Registro}
```
# Cambia el registro de eventos de Schannel. Pide reiniciar.
Set-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\SecurityProviders\SCHANNEL' EventLogging 7 -Type DWord
```
El 7 apunta también las conexiones que salen bien. Microsoft dice que [hace falta reiniciar](https://learn.microsoft.com/en-us/windows-server/security/tls/tls-registry-settings). En la prueba empezó a apuntar sin hacerlo, pero no cuentes con ello.
> **Ojo con el tamaño** En un servidor con mucho tráfico genera muchísimos eventos en el registro Sistema. Amplía su tamaño antes, o enciéndelo unas horas al día.
El evento dice el protocolo, pero no la dirección del cliente. Si aparece TLS 1.0 en el lado `server`, busca quién se conecta a esa hora en el registro de la aplicación, del cortafuegos o del balanceador.

## Arregla antes de cerrar {#fix | Arreglar}
| Quién | Qué suele hacer falta |
|---|---|
| Aplicaciones .NET antiguas | [Que usen lo que decida el sistema](https://learn.microsoft.com/en-us/dotnet/framework/network-programming/tls), con .NET Framework 4.7 o posterior |
| Scripts de PowerShell 5.1 | Quitar `SecurityProtocol = Tls`. [Búscalo aquí](/es/revisar-script-powershell/) |
| Clientes de SQL Server | Actualizar el controlador (ODBC, OLE DB o JDBC) |
| Impresoras, escáneres y aparatos | Actualizar el firmware o cambiarlos |

## Cierra {#disable | Cerrar}
Empieza por el lado `Server` de un servidor poco importante:
```
# Cambia los protocolos. Guarda antes una copia de la clave.
$base = 'SYSTEM\CurrentControlSet\Control\SecurityProviders\SCHANNEL\Protocols'
reg export "HKLM\$base" C:\schannel.reg /y
foreach ($p in 'TLS 1.0', 'TLS 1.1') {
  $k = "HKLM:\$base\$p\Server"
  New-Item $k -Force | Out-Null
  Set-ItemProperty $k Enabled 0 -Type DWord
}
```
Reinicia el servicio que atiende las conexiones o, mejor, el servidor. Para volver atrás, borra las dos claves que has creado, importa la copia y reinicia.
Hazlo por grupos, y deja el lado `Client` para el final: es el que corta tus propias llamadas a otros.

## Lo que no hemos probado {#limits | Límites}
- Una conexión real con TLS 1.0 o 1.1. Las máquinas de prueba los traían desactivados y no conseguimos reactivarlos sin reiniciar.
- El efecto en SQL Server ([mira antes qué versión tienes](/es/analisis/fin-soporte-sql-server-2017/)), en Exchange ni en aplicaciones de terceros.
- Los programas que no usan Schannel, como Java, OpenSSL o los navegadores: no salen en este registro.

## Fuentes {#sources | Fuentes}
Leídas el 30 de diciembre de 2026.
- [Microsoft: valores de registro de TLS](https://learn.microsoft.com/en-us/windows-server/security/tls/tls-registry-settings): protocolos y registro de eventos.
- [Microsoft: TLS en .NET Framework](https://learn.microsoft.com/en-us/dotnet/framework/network-programming/tls): qué cambiar en las aplicaciones.
- [Microsoft: características obsoletas](https://learn.microsoft.com/en-us/windows/whats-new/deprecated-features): TLS 1.0 y 1.1, desactivados por defecto en las versiones nuevas de Windows.
- [Consola Abierta: laboratorio](https://github.com/raycbn/consola-abierta/tree/main/labs/guides-ops): `lab-tls.ps1`.
