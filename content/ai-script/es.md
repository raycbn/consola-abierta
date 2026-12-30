slug: revisar-script-powershell-ia
title: Revisar un script de PowerShell escrito por una IA
h1: Antes de ejecutar un script escrito por una IA: siete comprobaciones
description: Siete comprobaciones para un script de PowerShell escrito por una IA, dos revisores automáticos comparados y un ejemplo que borraría un disco.
deck: Un script de IA suele funcionar a la primera. La pregunta es qué más hace, y qué pasa cuando algo falla.
crumb: Scripts escritos por una IA
labels: AI for IT · Automation Engineering
topics: ai-for-it automation-engineering it-operations
read: 5 min
date: 2026-12-30
summary: Dos scripts con fallos típicos, lo que encuentra cada revisor y lo que solo ves tú.
status: Ejemplos pasados por los dos revisores en Windows Server 2022 y 2025
aside: Sirve para = PowerShell, .cmd y .vbs | Tiempo = Diez minutos por script | Audiencia = Administración de sistemas | Riesgo principal = Un borrado con una variable vacía | Validación = Probado en laboratorio público
next: Hazlo ahora | Revisa un script en tu navegador | /es/revisar-script-powershell/ | No se envía nada. || Dentro de tu asistente | Conector de IA | /es/conector-ia/ | Pasa esta revisión antes de darte el script. || Lo que propone por costumbre | VBScript y WMIC | /es/analisis/vbscript-wmic-powershell/ | Por qué ya no valen y qué usar.
---
> **En resumen** Pásalo por [nuestro revisor](/es/revisar-script-powershell/) y por PSScriptAnalyzer: encuentran cosas distintas. Después léelo con las siete preguntas y pruébalo en una máquina que puedas perder.

## Un ejemplo que parece bueno {#example | El ejemplo}
«Hazme un script que borre los registros antiguos y reinicie IIS.» El resultado se parece mucho a esto:
```
# Cleans old logs and restarts the service / Borra registros antiguos y reinicia el servicio
param($LogPath, $Days = 30)
$ErrorActionPreference = "SilentlyContinue"
$os = Get-WmiObject Win32_OperatingSystem
Remove-Item "$LogPath\*" -Recurse -Force | Where-Object { $_.LastWriteTime -lt (Get-Date).AddDays(-$Days) }
Restart-Service W3SVC -Force
Write-Host "Done on $($os.CSName)"
```
Tiene cuatro problemas, y ninguno da error al ejecutarlo:
1. **Borra primero y filtra después.** El `Where-Object` va detrás del borrado: se lleva todos los archivos, no los antiguos.
2. **Si falta `$LogPath`, la ruta es `\*`**: la raíz del disco, con `-Recurse -Force`.
3. **Calla los errores** desde la segunda línea. Diría `Done` pase lo que pase.
4. **Usa `Get-WmiObject`**, que [no es de PowerShell 7](/es/analisis/tareas-programadas-powershell-7/).

## Dos revisores, dos miradas {#tools | Los revisores}
Pasamos ese script y otro, que crea una cuenta de servicio, por los dos:
| Problema | PSScriptAnalyzer 1.25 | Nuestro revisor |
|---|---|---|
| Borrado desde una variable | No | **Sí** |
| Errores silenciados | No | **Sí** |
| Reinicio de un servicio | No | **Sí** |
| Descarga código y lo ejecuta | Avisa de `Invoke-Expression` | **Sí** |
| Contraseña escrita | **Sí** | **Sí** |
| TLS 1.0 forzado | No | **Sí** |
| `Get-WmiObject` | **Sí** | **Sí** |
| Estilo y buenas prácticas | **Sí** | No |
```
Install-Module PSScriptAnalyzer -Scope CurrentUser
Invoke-ScriptAnalyzer -Path .\script.ps1
```
**Ninguno de los dos vio el primer problema**, el peor: que borra antes de filtrar. Eso solo se encuentra leyendo.

## Las siete preguntas {#questions | Las preguntas}
1. **¿Qué cambia?** Busca `Remove-`, `Set-`, `Stop-`, `Restart-` y `New-`. Si dice «solo lee», no debería haber ninguna.
2. **¿Qué pasa si una variable llega vacía?** Sobre todo en rutas y en filtros.
3. **¿Filtra antes de actuar?** Lee la tubería de izquierda a derecha.
4. **¿Qué pasa si falla a la mitad?** ¿Se puede lanzar dos veces?
5. **¿Existe cada orden?** `Get-Command Nombre`. Las IA a veces inventan un parámetro que suena bien.
6. **¿Con qué cuenta se ejecuta?** Si pide administrador del dominio para leer, algo sobra.
7. **¿Quién lo mantendrá?** Si no puedes explicarlo línea a línea, no lo pongas en una tarea programada.

## Pruébalo así {#try | La prueba}
```
# Enseña lo que haría sin hacerlo, en las órdenes que lo admiten
$WhatIfPreference = $true
.\script.ps1 -LogPath C:\Logs
$WhatIfPreference = $false
```
No todas las órdenes respetan `-WhatIf`, y los programas externos, ninguno. Después, una máquina de pruebas; luego, un servidor; al final, el resto.

## Pídelo mejor {#prompt | Pídelo mejor}
```
Escribe el script para Windows PowerShell 5.1 y PowerShell 7.
- Primero una versión que solo liste lo que tocaría.
- Con $ErrorActionPreference = 'Stop' y sin SilentlyContinue.
- Comprueba que cada parámetro obligatorio no esté vacío.
- Admite -WhatIf en todo lo que cambie algo.
- Di qué no has podido comprobar.
```

## Fuentes y límites {#sources | Fuentes}
- [Microsoft: PSScriptAnalyzer](https://learn.microsoft.com/en-us/powershell/utility-modules/psscriptanalyzer/overview): reglas y uso.
- [Consola Abierta: ejemplos y prueba](https://github.com/raycbn/consola-abierta/tree/main/labs/guides-ops): carpeta `samples` y `lab-review.ps1`.
Los dos scripts los escribimos nosotros para reunir fallos frecuentes. No miden cuántas veces se equivoca una IA concreta.
