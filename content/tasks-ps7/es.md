slug: tareas-programadas-powershell-7
title: Pasar tareas programadas a PowerShell 7
h1: Pasa tus tareas programadas de Windows PowerShell 5.1 a PowerShell 7 sin romperlas
description: Encuentra las tareas que usan Windows PowerShell 5.1, qué no es de PowerShell 7 en cada script y el fallo que se queda en 0. Probado en Windows Server.
deck: Cambiar powershell.exe por pwsh.exe es lo fácil. Lo difícil es enterarse de que la tarea ha dejado de hacer su trabajo.
crumb: Tareas a PowerShell 7
labels: Automation Engineering · IT Operations
topics: automation-engineering it-operations systems-infrastructure
read: 5 min
date: 2026-12-30
summary: Un inventario de tareas, tres diferencias que hemos medido y el orden para cambiarlas con vuelta atrás.
status: Inventario y diferencias probados en Windows Server 2022 y 2025 con PowerShell 7.6.11
aside: Producto = PowerShell 7.6 LTS | Sustituye a = Windows PowerShell 5.1 | Audiencia = Administración de sistemas | Riesgo principal = Tareas que fallan y dicen 0 | Validación = Probado en laboratorio público
next: Antes de empezar | Qué versión instalar | /es/analisis/powershell-7-6-migracion-empresarial/ | MSI, WSUS y despliegue por fases. || También se retira | VBScript y WMIC | /es/analisis/vbscript-wmic-powershell/ | Sus equivalentes, comprobados uno a uno. || Antes de ejecutar | Revisa un script | /es/revisar-script-powershell/ | Órdenes retiradas y riesgos, en tu navegador.
---
> **En resumen** Saca la lista de tareas que usan `powershell.exe` con el script de esta página. Cambia cada una por separado, haz que el script falle de verdad cuando falle y compara lo que produce, no solo el código de salida.

## Por qué ahora {#why | Por qué}
Windows PowerShell 5.1 sigue funcionando, pero Microsoft [lo marca como obsoleto en Windows Server 2028](/es/analisis/windows-server-2028-funciones-eliminadas/). No hay fecha de retirada. Hay tiempo para hacerlo bien, tarea a tarea.

## Encuentra las tareas {#find | Inventario}
Como administrador. Solo lee. Salta las tareas propias de Windows y busca en cada script lo que no es de PowerShell 7.
```
# Read-only / Solo lectura. Scheduled tasks that start Windows PowerShell 5.1, and what in their script PowerShell 7 does not have.
param([string]$TaskPath = '\*')
$gone = 'Get-WmiObject|gwmi|Invoke-WmiMethod|Set-WmiInstance|Register-WmiEvent|(?:Get|Write|New|Clear)-EventLog|Register-ScheduledJob|Add-PSSnapin|New-WebServiceProxy|^\s*workflow\s|-Encoding\s+Byte|(?:Get|Start|Test)-DscConfiguration'
Get-ScheduledTask -TaskPath $TaskPath | Where-Object { $_.TaskPath -notlike '\Microsoft\*' } | ForEach-Object {
  $task = $_
  foreach ($a in $task.Actions | Where-Object { $_.Execute -match 'powershell(\.exe)?"?$' }) {
    $file = if ($a.Arguments -match '-f(?:ile)?\s+(?:"([^"]+)"|(\S+))') { [Environment]::ExpandEnvironmentVariables("$($Matches[1])$($Matches[2])") }
    $found = if ($file -and (Test-Path -LiteralPath $file)) { (Select-String -LiteralPath $file -Pattern $gone | ForEach-Object { "$($_.LineNumber): $($_.Matches[0].Value.Trim())" }) -join '; ' }
    [pscustomobject]@{
      Task = $task.TaskPath + $task.TaskName; State = $task.State; RunAs = $task.Principal.UserId; LastResult = (Get-ScheduledTaskInfo $task).LastTaskResult
      Script = if ($file) { $file } else { $a.Arguments }; NotIn7 = if ($found) { $found } elseif (-not $file) { 'Inline command: read it' } elseif (-not (Test-Path -LiteralPath $file)) { 'Script not readable from here' } else { '' }
    }
  }
}
```
En la prueba, una tarea con dos órdenes antiguas salió así:
```
Task   : \LabOld
RunAs  : SYSTEM
Script : C:\lab\old.ps1
NotIn7 : 1: Get-WmiObject; 2: Get-EventLog
```
`Inline command` quiere decir que la tarea lleva el código escrito dentro, sin archivo. Léela a mano.

## Tres diferencias que hemos medido {#differences | Diferencias}
### 1. Get-WmiObject parece funcionar
Microsoft [lo quitó de PowerShell 7](https://learn.microsoft.com/en-us/powershell/scripting/whats-new/differences-from-windows-powershell). Aun así, en nuestra prueba respondió. PowerShell 7 abrió por detrás una sesión de Windows PowerShell 5.1, llamada `WinPSCompatSession`, y se lo pidió a ella. [Es una función documentada](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_windows_powershell_compatibility).
Tiene dos trampas. El resultado es una copia sin métodos: `GetOwner()` ya no está. Y depende de que la 5.1 siga instalada, que es justo de lo que te quieres separar.
| Orden | En PowerShell 7.6.11 | Usa |
|---|---|---|
| `Get-WmiObject`, `Invoke-WmiMethod` | Por la sesión oculta | `Get-CimInstance`, `Invoke-CimMethod` |
| `Get-EventLog`, `Write-EventLog` | Por la sesión oculta | `Get-WinEvent` para leer |
| `New-WebServiceProxy` | Por la sesión oculta | `Invoke-RestMethod` |
| `Register-ScheduledJob`, `Add-PSSnapin` | No existe | Tareas programadas y módulos |
| Órdenes de WSUS | Bloqueadas a propósito | Déjalas en 5.1 |
### 2. Una tarea que falla puede decir 0
Esto pasa igual en las dos versiones, y es lo que esconde los demás problemas:
| El script… | 5.1 | 7 |
|---|---|---|
| Llama a una orden que no existe | 0 | 0 |
| Lo mismo, con `$ErrorActionPreference = 'Stop'` | 1 | 1 |
| Tiene un error que no lo detiene | 0 | 0 |
| Termina con `exit 3` | 3 | 3 |
### 3. Los archivos salen con otra codificación
`Out-File` escribe UTF-16 en la 5.1 y UTF-8 sin marca en la 7. Si otro programa lee ese archivo, fija la codificación con `-Encoding`.

## El cambio, tarea a tarea {#change | El cambio}
1. **Guarda la tarea** para poder volver: `Export-ScheduledTask -TaskName 'Informe' | Set-Content .\Informe.xml`.
2. **Haz que el script avise.** Pon `$ErrorActionPreference = 'Stop'` en la primera línea y pruébalo todavía en la 5.1. Saldrán fallos que ya tenías.
3. **Sustituye** lo que marque el inventario.
4. **Cambia el ejecutable:**
```
# Cambia la tarea. Conserva la cuenta y el horario.
$pwsh = 'C:\Program Files\PowerShell\7\pwsh.exe'
$new = New-ScheduledTaskAction -Execute $pwsh -Argument '-NoProfile -File "C:\Scripts\informe.ps1"'
Set-ScheduledTask -TaskName 'Informe' -Action $new
```
5. **Compara el resultado**, no el código: el archivo, el correo o las filas que produce, con los de la semana anterior.
Si la tarea usa una cuenta con contraseña guardada, `Set-ScheduledTask` puede pedírtela otra vez.

## Para volver atrás {#rollback | Volver atrás}
```
Register-ScheduledTask -TaskName 'Informe' -Xml (Get-Content .\Informe.xml -Raw) -Force
```

## Lo que no hemos probado {#limits | Límites}
- Tareas con cuentas de dominio o cuentas de servicio administradas.
- Módulos de otros fabricantes. Pregunta si admiten PowerShell 7 antes de cambiar.
- Windows Server 2016 y 2019.

## Fuentes {#sources | Fuentes}
Leídas el 30 de diciembre de 2026.
- [Microsoft: diferencias entre Windows PowerShell y PowerShell 7](https://learn.microsoft.com/en-us/powershell/scripting/whats-new/differences-from-windows-powershell): módulos y órdenes que ya no vienen.
- [Microsoft: compatibilidad con Windows PowerShell](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_windows_powershell_compatibility): la sesión oculta, sus límites y los módulos bloqueados.
- [Consola Abierta: laboratorio](https://github.com/raycbn/consola-abierta/tree/main/labs/guides-ops): `lab-tasks.ps1` y `lab-gone.ps1`.
