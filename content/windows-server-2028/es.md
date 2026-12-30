slug: windows-server-2028-funciones-eliminadas
title: Windows Server 2028: qué desaparece
h1: Qué desaparece en Windows Server 2028 y cómo saber si lo usas hoy
description: WSUS, WINS, SMBv1, VBScript, WMIC y el arranque BIOS desaparecen en Windows Server 2028. Lista completa, sustitutos y script de solo lectura probado.
deck: La versión final aún no ha salido, pero la lista de retiradas ya es pública. Comprobar un servidor lleva un minuto; quitar una dependencia puede llevar un año.
crumb: Windows Server 2028
labels: Systems & Infrastructure · IT Operations
topics: systems-infrastructure it-operations
read: 5 min
date: 2026-12-29
summary: La lista de funciones retiradas y obsoletas, su sustituto y un script probado que te dice cuáles usas en cada servidor.
status: Script probado en Windows Server 2022 y 2025 · lista contrastada con Microsoft Learn
aside: Producto = Windows Server 2028 (versión preliminar) | Fecha = Sin fecha de lanzamiento en la documentación | Audiencia = Administración de sistemas | Riesgo principal = Scripts antiguos que dejan de funcionar | Validación = Script probado en laboratorio público
next: La retirada más comentada | Sustituir WSUS | /es/analisis/sustituir-wsus/ | Plazos reales, alternativas y plan por fases. || Windows PowerShell 5.1 | Preparar PowerShell 7.6 | /es/analisis/powershell-7-6-migracion-empresarial/ | Qué versión instalar y cómo inventariar. || También en 2027 | Fechas límite de Microsoft | /es/analisis/fechas-limite-microsoft-2027/ | Calendario para servidores, con archivo para tu agenda.
---
> **En resumen** Windows Server 2028 retira WSUS, WINS, SMBv1, VBScript, WMIC, el arranque en modo BIOS y varias opciones de acceso remoto. También marca como obsoleto Windows PowerShell 5.1. Tus servidores actuales no cambian. Pasa el script de esta página ahora y convierte lo que encuentre en tareas con responsable.

## Lo que se retira {#removed | Lo que se retira}
Esta es [la lista de Microsoft](https://learn.microsoft.com/en-us/windows-server/get-started/removed-deprecated-features-windows-server) consultada el 29 de diciembre de 2026. Windows Server 2028 sigue en versión preliminar, y la propia página avisa de que los planes pueden cambiar.
| Función | Qué pasa | Sustituto |
|---|---|---|
| WSUS | No se podrá instalar el rol | Microsoft no nombra uno. Mira [las alternativas](/es/analisis/sustituir-wsus/) |
| WINS | Desaparece el rol | Resolución de nombres por DNS |
| SMBv1 | Ya no viene incluido | SMBv2 o SMBv3 en clientes y equipos |
| VBScript | Viene [desactivado por defecto](https://techcommunity.microsoft.com/blog/windows-itpro-blog/vbscript-deprecation-frequently-asked-questions/4581478): los scripts fallan si nadie lo activa. Se eliminará más adelante | [PowerShell](/es/analisis/vbscript-wmic-powershell/) |
| WMIC | Desaparece la orden `wmic`; WMI sigue | PowerShell |
| Arranque en BIOS | Hace falta UEFI. Las máquinas virtuales deben ser de generación 2 | Máquina nueva con UEFI |
| DirectAccess | Se retira | Always On VPN |
| PPTP y L2TP | Se retiran | IKEv2 o SSTP |
| Máquinas virtuales blindadas | Se retiran | Trusted VMs, si cumplen tus requisitos |
| `at.exe` | Se retira | `schtasks` |
| .NET Framework 3.5 | Deja de venir incluido | Instalador independiente |

## Lo que queda obsoleto {#deprecated | Obsoleto}
Obsoleto significa que sigue ahí, pero que Microsoft piensa quitarlo más adelante.
- **Windows PowerShell 5.1.** Es el cambio con más alcance, porque casi todas las tareas programadas lo usan. Microsoft recomienda probar los scripts con PowerShell 7. Hoy la versión adecuada para servidores es [la 7.6 LTS](/es/analisis/powershell-7-6-migracion-empresarial/).
- **WDS y su arranque por red.** Si despliegas equipos por PXE, haz inventario de qué depende de él.
- **BranchCache.**

## Comprueba un servidor en un minuto {#check | Comprobarlo}
El script solo lee. Mira los roles instalados, el modo de arranque y las tareas programadas. [Descargar Get-WindowsServer2028Readiness.ps1](/assets/resources/Get-WindowsServer2028Readiness.ps1)
```
# Windows PowerShell 5.1, como administrador
.\Get-WindowsServer2028Readiness.ps1 | Format-Table -AutoSize -Wrap

# Busca también en tus carpetas de scripts y guarda el resultado
.\Get-WindowsServer2028Readiness.ps1 -ScriptPath D:\Scripts |
  Export-Csv .\ws2028.csv -NoTypeInformation -Encoding UTF8
```
Fíjate en las filas con el estado `In use`. Este es un fragmento real de la prueba en Windows Server 2025, con dependencias puestas a propósito:
```
Item                                    Change     Status  Detail
WINS                                    Removed    In use  Feature WINS is installed
VBScript (scheduled task)               Removed    In use  \LabVbs
Windows PowerShell 5.1 (scheduled task) Deprecated In use  \LabPs
WMIC (called from)                      Removed    In use  C:\lab-scripts\inv.cmd
Legacy BIOS boot                        Removed    Not in use  This server boots with UEFI
```

## Lo que el script no ve {#blind | Lo que no ve}
- **Programas compilados** que llaman a `wmic` o a VBScript por dentro. Pregunta al fabricante.
- **Clientes que dependen del servidor**: un equipo antiguo que solo habla SMBv1 o que busca nombres por WINS.
- **Scripts de inicio de sesión y de directiva de grupo.** Pasa a `-ScriptPath` la carpeta SYSVOL del dominio.
- **Scripts que montan el nombre de la orden por partes.** La búsqueda es de texto.
Un «no encontrado» significa que no aparece donde mira, no que puedas borrar nada.

## Qué hacer primero {#plan | Por dónde empezar}
1. **[SMBv1](/es/analisis/auditar-smb1-windows-server/)**, porque es un riesgo hoy, no en 2028.
2. **VBScript y WMIC**, porque fallan sin avisar: la tarea se lanza y no hace su trabajo.
3. **Máquinas virtuales de generación 1.** No las conviertas ahora: créalas de generación 2 cuando toque renovarlas.
4. **WSUS**, con calma. [Mantiene el soporte](/es/analisis/sustituir-wsus/) en Windows Server 2025 durante todo su ciclo.
Si vas a sustituir Windows Server 2016, este es el momento de quitar dependencias, no de copiarlas al servidor nuevo. Aquí tienes [cómo decidir servidor a servidor](/es/analisis/fin-soporte-windows-server-2016/).

> **¿Tienes muchos servidores?** La [Revisión 2027](/es/revision-2027/) (49 €) los mira todos, ordena lo que caduca y comprueba el plan que escriba tu IA.

## Fuentes y límites {#sources | Fuentes}
- [Microsoft Learn — Funciones retiradas u obsoletas en Windows Server](https://learn.microsoft.com/en-us/windows-server/get-started/removed-deprecated-features-windows-server): lista completa y sustitutos.
- [Código y pruebas en GitHub](https://github.com/raycbn/consola-abierta/tree/main/labs/ws2028): el laboratorio se puede repetir.
Revisión: 29 de diciembre de 2026. Script probado en Windows Server 2022 y 2025, no en 2016, 2019 ni en la versión preliminar de 2028.
