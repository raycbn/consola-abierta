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
