slug: revisar-plan-recuperacion-ia
title: Revisar un plan de recuperación escrito por una IA
h1: Tu IA te ha escrito un plan de recuperación. Comprueba esto antes de firmarlo
description: Un script que revisa el orden, los tiempos y los huecos de un plan de recuperación, escrito por una IA o por una persona. Con ejemplo y límites.
deck: Los planes escritos con IA se leen muy bien. Eso es lo peligroso: un orden imposible y un tiempo inventado suenan igual que los de verdad.
crumb: Plan de recuperación con IA
labels: Resilience & Recovery · AI for IT
topics: resilience-recovery ai-for-it it-operations
read: 4 min
date: 2026-12-30
summary: Pide el plan en una tabla, pásale un script y encuentra lo que un texto bien escrito esconde.
status: Script probado en Windows Server 2022 y 2025 con un plan de ejemplo
aside: Sirve para = Planes de recuperación de servicios | Entrada = Un CSV con siete columnas | Audiencia = Administración de sistemas · Continuidad | Riesgo principal = Firmar tiempos que nadie ha medido | Validación = Probado en laboratorio público
next: El dato que falta | Prueba a restaurar Active Directory | /es/analisis/probar-restauracion-active-directory/ | De ahí sale el primer tiempo real. || Con todo el detalle | Kit de DR verificable | /es/kit-dr-verificable/ | Compara el informe de tu IA con los datos de la prueba. || El mismo problema | Scripts escritos por una IA | /es/analisis/revisar-script-powershell-ia/ | Qué comprobar antes de ejecutarlos.
---
> **En resumen** No revises la redacción: revisa los datos. Pídele a la IA que ponga el plan en una tabla, pásale el script de esta página y vuelve a ella solo con los fallos.

## Lo que falla en estos planes {#failures | Qué falla}
Una IA no conoce tus servidores. Rellena lo que no sabe con algo razonable, y no siempre lo dice.
- **El orden.** Pone la aplicación antes que la base de datos que necesita.
- **La suma.** Cada servicio cumple su objetivo por separado, pero nadie ha sumado lo que espera a los anteriores.
- **Los tiempos.** «Restaurar SQL Server: 45 minutos.» ¿Quién lo ha medido?
- **Los nombres.** «Responsable: [por confirmar]» se queda así hasta el día del incidente.
- **Lo que falta.** Depende de algo que no sale en el plan: DNS, un certificado o la red.

## Pide el plan en una tabla {#ask | La tabla}
Copia esto en tu asistente, debajo del plan. No pegues nombres reales de servidores si tu empresa no lo permite:
```
Convierte el plan en un CSV con estas columnas:
service,depends_on,step,restore_minutes,rto_minutes,owner,last_restore_test
- Separa varias dependencias con punto y coma.
- Las fechas, como 2026-12-30.
- Si un dato no te lo he dado yo, deja la celda vacía. No lo estimes.
```
La última línea es la importante: las celdas vacías son tu lista de tareas.

## Pásale el script {#script | El script}
Solo lee el archivo. No se conecta a nada.
```
# Read-only / Solo lectura. Checks the arithmetic and the gaps of a recovery plan kept as a CSV file.
# Columns: service, depends_on (separated by ;), step, restore_minutes, rto_minutes, owner, last_restore_test (yyyy-MM-dd)
param([Parameter(Mandatory)][string]$Path, [int]$MaxTestAgeDays = 365, [datetime]$Today = (Get-Date).Date)
$rows = @(Import-Csv -LiteralPath $Path); $by = @{}
function Out-Problem($service, $problem) { [pscustomobject]@{ Service = $service; Problem = $problem } }
foreach ($r in $rows) { if ($by[$r.service]) { Out-Problem $r.service 'Appears twice' }; $by[$r.service] = $r }
$finish = @{}
function Get-Finish($name, $trail) {
  if ($trail -contains $name) { return [double]::PositiveInfinity }
  if ($finish.ContainsKey($name)) { return $finish[$name] }
  $r = $by[$name]; [double]$start = 0
  foreach ($d in $r.depends_on -split ';' | ForEach-Object Trim | Where-Object { $_ -and $by[$_] }) { $start = [math]::Max($start, (Get-Finish $d ($trail + $name))) }
  $own = 0; $null = [int]::TryParse($r.restore_minutes, [ref]$own)
  $finish[$name] = $start + $own; $finish[$name]
}
foreach ($r in $rows) {
  $n = 0; $s = $r.service
  if (-not $r.owner -or $r.owner -match '^\W*(?:tbd|pending|pendiente|xxx|\?+|n/?a)\W*$|^\[') { Out-Problem $s 'No owner' }
  if (-not [int]::TryParse($r.restore_minutes, [ref]$n) -or $n -le 0) { Out-Problem $s 'No restore time' }
  foreach ($d in $r.depends_on -split ';' | ForEach-Object Trim | Where-Object { $_ }) {
    if (-not $by[$d]) { Out-Problem $s "Depends on '$d', which is not in the plan" }
    elseif ([int]$by[$d].step -ge [int]$r.step) { Out-Problem $s "Starts before or together with '$d', which it needs" }
  }
  $end = Get-Finish $s @()
  if ([double]::IsInfinity($end)) { Out-Problem $s 'Circular dependency' }
  elseif ([int]::TryParse($r.rto_minutes, [ref]$n) -and $end -gt $n) { Out-Problem $s "Back after $end min, with a target of $n" }
  elseif (-not $r.rto_minutes) { Out-Problem $s 'No target (RTO)' }
  $t = [datetime]::MinValue
  if (-not [datetime]::TryParseExact($r.last_restore_test, 'yyyy-MM-dd', [cultureinfo]::InvariantCulture, 'None', [ref]$t)) { Out-Problem $s 'Restore never tested, or no date' }
  elseif ($t -gt $Today) { Out-Problem $s 'Test date in the future' }
  elseif (($Today - $t).Days -gt $MaxTestAgeDays) { Out-Problem $s "Last tested $(($Today - $t).Days) days ago" }
}
```
Con [nuestro plan de ejemplo](https://github.com/raycbn/consola-abierta/blob/main/labs/guides-ops/dr-plan-sample.csv), de seis servicios y aspecto correcto, encuentra siete problemas:
```
SQL Server   Last tested 576 days ago
ERP          No owner
ERP          Starts before or together with 'File server', which it needs
ERP          Back after 245 min, with a target of 180
File server  Restore never tested, or no date
Intranet     Depends on 'Reports', which is not in the plan
Intranet     Test date in the future
```
El cuarto es el que no se ve leyendo. El ERP tarda 45 minutos, muy por debajo de sus 180. Pero espera a la red, al directorio y al servidor de archivos: en total, 245.

## Lo que el script no puede saber {#human | Lo que miras tú}
1. **¿De dónde sale cada tiempo?** Si no hay una prueba con fecha, es una opinión.
2. **¿Quién puede hacerlo sin ti?** Dale el plan a otra persona y que lo siga en voz alta.
3. **¿Dónde está guardado?** Si está en el servidor que ha caído, no hay plan.
4. **¿Funcionan las claves y las licencias** en el sitio de recuperación?
5. **¿Quién decide activarlo**, y a partir de qué hora?
El script supone que los servicios sin relación se restauran a la vez. Si sois dos personas, el tiempo real será mayor.

## Después {#next | Después}
Vuelve a la IA con la lista de fallos y pídele que corrija solo eso. Pásale el script otra vez. Cuando salga limpio, [haz una prueba](/es/analisis/disenar-prueba-disaster-recovery-medir-recuperacion-servicio/) y sustituye los tiempos estimados por los medidos.

## Fuentes y límites {#sources | Fuentes}
- [Consola Abierta: script, plan de ejemplo y prueba](https://github.com/raycbn/consola-abierta/tree/main/labs/guides-ops): `dr-plan-check.ps1` y `lab-plan.ps1`.
- [NIST SP 800-34](https://csrc.nist.gov/pubs/sp/800/34/r1/upd1/final): guía de planes de contingencia, para lo que un script no cubre.
Un resultado limpio dice que la tabla es coherente. No dice que el plan funcione.
