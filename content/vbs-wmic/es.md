slug: vbscript-wmic-powershell
title: VBScript y WMIC: equivalencias en PowerShell
h1: VBScript y WMIC desaparecen: su equivalente en PowerShell, comprobado
description: Tabla de órdenes de WMIC y VBScript con su equivalente en PowerShell, comprobadas en Windows Server 2022 y 2025, y cómo encontrar los scripts afectados.
deck: En Windows Server 2025, WMIC ya no venía instalado en nuestra prueba. VBScript sigue, pero con fecha.
crumb: VBScript y WMIC
labels: Automation Engineering · Systems & Infrastructure
topics: automation-engineering systems-infrastructure it-operations
read: 5 min
date: 2026-12-30
summary: Dónde está cada uno hoy, una tabla comprobada orden a orden y cómo encontrar los scripts que dependen de ellos.
status: Equivalencias comprobadas en Windows Server 2022 y 2025
aside: Afecta a = Scripts .vbs, .cmd y programas que llaman a wmic | Primera víctima = WMIC en Windows Server 2025 | Audiencia = Administración de sistemas | Riesgo principal = Tareas que fallan sin avisar | Validación = Probado en laboratorio público
next: El siguiente paso | Tareas a PowerShell 7 | /es/analisis/tareas-programadas-powershell-7/ | El inventario y lo que cambia. || La lista completa | Qué quita Windows Server 2028 | /es/analisis/windows-server-2028-funciones-eliminadas/ | Con un script que dice qué usas. || Comprueba un script | Revisar antes de ejecutar | /es/revisar-script-powershell/ | Encuentra WMIC, VBScript y otros riesgos.
---
> **En resumen** WMIC ya falta en instalaciones nuevas de Windows Server 2025. VBScript viene instalado ahí, y Microsoft lo desactivará por defecto en Windows Server 2028. Busca hoy los scripts que los usan y cámbialos con la tabla de abajo. Son dos de [las funciones que se retiran](/es/analisis/windows-server-2028-funciones-eliminadas/).

## En qué punto está cada uno {#status | Situación}
| | Windows Server 2022 | Windows Server 2025 | Después |
|---|---|---|---|
| WMIC | Instalado | **No instalado** en nuestra prueba; se podía añadir | [Microsoft ya lo ha quitado](https://learn.microsoft.com/en-us/windows/whats-new/deprecated-features) de Windows 11 24H2 y posteriores |
| VBScript | Instalado | Instalado, como característica opcional | [Desactivado por defecto](https://techcommunity.microsoft.com/blog/windows-itpro-blog/vbscript-deprecation-frequently-asked-questions/4581478) en Windows Server 2028; se eliminará más adelante, sin fecha |
Lo de Windows Server 2025 lo vimos en las máquinas de GitHub. Compruébalo en las tuyas. Solo lee:
```
Get-Command wmic -ErrorAction SilentlyContinue
Get-WindowsCapability -Online | Where-Object Name -match 'VBSCRIPT|WMIC'
```
Solo desaparece la orden `wmic`. WMI, que es de donde saca los datos, sigue ahí y PowerShell lo lee.

## WMIC, orden a orden {#wmic | WMIC}
En Windows Server 2022, donde están los dos, comprobamos que ocho consultas daban lo mismo. Estas son:
| WMIC | PowerShell |
|---|---|
| `wmic os get Caption` | `(Get-CimInstance Win32_OperatingSystem).Caption` |
| `wmic bios get SerialNumber` | `(Get-CimInstance Win32_BIOS).SerialNumber` |
| `wmic computersystem get Domain` | `(Get-CimInstance Win32_ComputerSystem).Domain` |
| `wmic cpu get NumberOfCores` | `(Get-CimInstance Win32_Processor).NumberOfCores` |
| `wmic logicaldisk where DeviceID="C:" get Size` | `(Get-CimInstance Win32_LogicalDisk -Filter "DeviceID='C:'").Size` |
| `wmic service where Name="wuauserv" get StartMode` | `(Get-CimInstance Win32_Service -Filter "Name='wuauserv'").StartMode` |
| `wmic process where Name="lsass.exe" get ProcessId` | `(Get-CimInstance Win32_Process -Filter "Name='lsass.exe'").ProcessId` |
| `wmic share where Name="C$" get Path` | `(Get-CimInstance Win32_Share -Filter "Name='C$'").Path` |
Si un archivo `.cmd` necesita el dato, llama a PowerShell desde él:
```
for /f "delims=" %%a in ('powershell -NoProfile -Command "(Get-CimInstance Win32_BIOS).SerialNumber"') do set SERIAL=%%a
```
No cambies `wmic product` por `Win32_Product`: esa consulta comprueba cada programa instalado y puede repararlo. Lee las claves `Uninstall` del registro.

## VBScript, lo más habitual {#vbscript | VBScript}
Este grupo lo pasamos por los dos lenguajes en Windows Server 2022 y 2025, con el mismo resultado:
| VBScript | PowerShell |
|---|---|
| `CreateObject("WScript.Network").ComputerName` | `$env:COMPUTERNAME` |
| `DateAdd("d", -7, Now)` | `(Get-Date).AddDays(-7)` |
| `sh.RegRead("HKLM\…\CurrentBuild")` | `Get-ItemPropertyValue 'HKLM:\…' CurrentBuild` |
| `sh.ExpandEnvironmentStrings("%SystemRoot%")` | `$env:SystemRoot` |
| `fso.CreateTextFile` y `WriteLine` | `Set-Content`, con `-Encoding` |
No traduzcas línea a línea un script largo. Escribe qué entra y qué sale, hazlo de nuevo y compara los dos resultados con los mismos datos.

## Encuentra los que te afectan {#find | Encontrarlos}
Solo lee. Pásale también la carpeta SYSVOL del dominio, donde están los scripts de inicio de sesión:
```
$folders = 'C:\Scripts', 'D:\Tareas'
Get-ChildItem $folders -Recurse -File -Include *.vbs, *.cmd, *.bat, *.ps1 -ErrorAction SilentlyContinue |
  Where-Object { $_.Extension -eq '.vbs' -or (Select-String -LiteralPath $_.FullName -Pattern '\bwmic(\.exe)?\s|\b[cw]script(\.exe)?\s|\.vbs\b' -Quiet) } |
  Select-Object FullName, LastWriteTime
```
Lo que no verás así son los programas ya compilados que llaman a `wmic` por dentro. Pregunta al fabricante: instaladores, copias de seguridad y agentes de supervisión son los sospechosos habituales.
> **Windows también usa VBScript** `slmgr.vbs`, que activa licencias, y `winrm.vbs` seguían en Windows Server 2025. Si quitas la característica para probar, comprueba antes que no los necesitas.

## Si no te da tiempo {#stopgap | Mientras tanto}
En Windows Server 2025 puedes volver a poner WMIC. Es un parche: apunta una fecha para quitarlo.
```
Add-WindowsCapability -Online -Name 'WMIC~~~~'
```
Esto cambia el servidor y puede necesitar internet. Nosotros no lo hemos probado.

## Fuentes {#sources | Fuentes}
Leídas el 30 de diciembre de 2026.
- [Microsoft: características obsoletas de Windows](https://learn.microsoft.com/en-us/windows/whats-new/deprecated-features): situación de WMIC y VBScript.
- [Microsoft: preguntas sobre la retirada de VBScript](https://techcommunity.microsoft.com/blog/windows-itpro-blog/vbscript-deprecation-frequently-asked-questions/4581478): las tres fases.
- [Consola Abierta: laboratorio](https://github.com/raycbn/consola-abierta/tree/main/labs/guides-ops): `lab-vbs.ps1`.
