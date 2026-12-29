slug: auditar-smb1-windows-server
title: Auditar SMBv1 en Windows Server
h1: Quién sigue usando SMBv1 en tu red: cómo saberlo antes de Windows Server 2028
description: Encuentra impresoras, escáneres y equipos que aún usan SMBv1. Auditoría probada en Windows Server 2022 y 2025, incluso con SMBv1 ya desinstalado.
deck: Windows Server 2028 ya no trae SMBv1 ni deja activarlo. Un registro que casi nadie enciende te da la dirección de cada equipo que lo intenta.
crumb: Auditar SMBv1
labels: Systems & Infrastructure · Security
topics: systems-infrastructure it-operations
read: 5 min
date: 2026-12-30
summary: Cómo encender la auditoría, un informe probado con la dirección de cada cliente y el orden para retirar SMBv1 sin cortar a nadie.
status: Auditoría e informe probados en Windows Server 2022 y 2025
aside: Producto = Windows Server 2016 a 2025 | Fecha límite = La próxima versión de Windows Server | Audiencia = Administración de sistemas · Seguridad | Riesgo principal = Escáneres y equipos antiguos que guardan en carpetas compartidas | Validación = Probado en laboratorio público
next: La siguiente versión | Qué desaparece en Windows Server 2028 | /es/analisis/windows-server-2028-funciones-eliminadas/ | La lista completa y un script que te dice qué usas. || El mismo problema, otro protocolo | Firma NTLM en mayo de 2027 | /es/analisis/firma-ntlm-obligatoria-mayo-2027/ | Encuentra los clientes que dejarán de entrar. || Mira tus servidores | Comprobador de versiones | /es/comprobador-versiones/ | Pega tu lista y ve qué le falta a cada uno.
---
> **En resumen** Enciende la auditoría de SMBv1 en tus servidores de archivos, déjala un mes y saca el informe de esta página. Funciona aunque SMBv1 ya esté desinstalado: lo comprobamos. Después arregla cada cliente y quita SMBv1 donde quede.

## Por qué ahora {#why | Por qué ahora}
SMBv1 es el protocolo antiguo para compartir archivos, y Microsoft desaconseja usarlo por sus fallos de seguridad. Desde Windows Server 2019 no viene instalado. En [la versión preliminar de Windows Server 2028](https://learn.microsoft.com/en-us/windows-server/storage/file-server/troubleshoot/detect-enable-and-disable-smbv1-v2-v3) ya no está y no se puede activar, y [no es lo único que desaparece](/es/analisis/windows-server-2028-funciones-eliminadas/).
Quien suele seguir usándolo no es un PC: son escáneres que guardan en una carpeta, impresoras multifunción, máquinas de taller y discos de red antiguos.

## Paso 1: mira cómo está cada servidor {#status | Estado}
```
# Solo lectura.
Get-SmbServerConfiguration | Select-Object EnableSMB1Protocol, AuditSmb1Access
Get-WindowsFeature FS-SMB1* | Format-Table Name, InstallState
```

## Paso 2: enciende la auditoría {#audit | Auditoría}
```
# Cambia un ajuste del servidor. No reinicia ni corta conexiones.
Set-SmbServerConfiguration -AuditSmb1Access $true
```
Desde ese momento, cada intento con SMBv1 deja un evento 3000 en el registro `Microsoft-Windows-SMBServer/Audit`, con la dirección del cliente.
> **Sirve también si ya lo quitaste** En nuestra prueba SMBv1 no estaba instalado. Un cliente que solo hablaba SMBv1 fue rechazado y, aun así, el evento 3000 guardó su dirección. Sin la auditoría solo queda el evento 1001 del registro operativo, que avisa del intento pero no dice de quién.

## Paso 3: saca el informe {#script | Informe}
```
# Solo lectura. Quién ha usado SMBv1.
Get-WinEvent -FilterHashtable @{ LogName = 'Microsoft-Windows-SMBServer/Audit'; Id = 3000 } -ErrorAction SilentlyContinue |
  Group-Object { [string]$_.Properties[0].Value } |
  Select-Object @{ n = 'Client'; e = { $_.Name } }, Count,
    @{ n = 'Last'; e = { ($_.Group | Measure-Object TimeCreated -Maximum).Maximum } } |
  Sort-Object Last -Descending
```
Devuelve una fila por cliente, con las veces que lo intentó y la última. Para mirar varios servidores a la vez:
```
Invoke-Command -ComputerName archivos1, archivos2 -FilePath .\smb1-report.ps1 |
  Select-Object PSComputerName, Client, Count, Last
```
Este segundo comando necesita acceso remoto de PowerShell y no lo hemos probado entre dos servidores. Deja la auditoría al menos un mes: un escáner que se usa a final de mes no aparece en una semana. El registro tiene un tamaño máximo y borra lo más antiguo, así que guarda el informe cada semana.

## Paso 4: arregla cada cliente {#fix | Arreglos}
| Qué es | Qué hacer |
|---|---|
| Impresora o escáner | Busca una versión nueva de su software y activa SMBv2 o SMBv3 en su menú de red |
| Disco de red | Sube la versión mínima de SMB en su configuración |
| Windows XP o Server 2003 | No tienen SMBv2. Aíslalos o sustitúyelos |
| Máquina que no se puede actualizar | Cambia el método: correo, SFTP o un equipo intermedio aislado |
| Dirección que nadie reconoce | Búscala en el DHCP y en el conmutador antes de cortarla |

## Paso 5: quítalo {#remove | Quitarlo}
Primero desactívalo, que se deshace en un segundo:
```
Set-SmbServerConfiguration -EnableSMB1Protocol $false
```
Si en unas semanas nadie se queja, quita la característica. Necesita reinicio:
```
Uninstall-WindowsFeature FS-SMB1
```
En los controladores de dominio ve con más cuidado: un equipo antiguo puede necesitar SMBv1 para leer sus directivas. Deja la auditoría encendida después, porque te seguirá avisando de quien lo intente. No hemos probado la desinstalación, porque los servidores del laboratorio ya venían sin SMBv1.

## Fuentes {#sources | Fuentes}
Leídas el 30 de diciembre de 2026.
- [Microsoft — SMBv1, SMBv2 and SMBv3](https://learn.microsoft.com/en-us/windows-server/storage/file-server/troubleshoot/detect-enable-and-disable-smbv1-v2-v3): auditoría, desactivación y versiones.
- [Consola Abierta — laboratorio público](https://github.com/raycbn/consola-abierta/tree/main/labs/guides-2027): scripts y pruebas de esta página.
