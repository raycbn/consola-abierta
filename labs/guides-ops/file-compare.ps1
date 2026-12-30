# Read-only / Solo lectura. Compares two folder trees after a copy: missing files, sizes, dates and permissions.
param([Parameter(Mandatory)][string]$Source, [Parameter(Mandatory)][string]$Destination, [switch]$Permissions, [switch]$Hash)
function Get-Tree($root) {
  $root = (Resolve-Path -LiteralPath $root).ProviderPath.TrimEnd('\'); $map = @{}
  Get-ChildItem -LiteralPath $root -Recurse -Force -ErrorAction SilentlyContinue -ErrorVariable script:denied | ForEach-Object { $map[$_.FullName.Substring($root.Length)] = $_ }
  foreach ($e in $script:denied) { Write-Warning "Not read: $($e.TargetObject)" }
  $map
}
$a = Get-Tree $Source; $b = Get-Tree $Destination
foreach ($path in ($a.Keys + $b.Keys | Sort-Object -Unique)) {
  $x = $a[$path]; $y = $b[$path]
  $why = if (-not $y) { 'Missing in destination' } elseif (-not $x) { 'Only in destination' } elseif (-not $x.PSIsContainer) {
    if ($x.Length -ne $y.Length) { 'Size' } elseif ([math]::Abs(($x.LastWriteTimeUtc - $y.LastWriteTimeUtc).TotalSeconds) -gt 2) { 'Date' } elseif ($Hash -and (Get-FileHash -LiteralPath $x.FullName).Hash -ne (Get-FileHash -LiteralPath $y.FullName).Hash) { 'Content' }
  }
  if (-not $why -and $Permissions -and (Get-Acl -LiteralPath $x.FullName).Sddl -ne (Get-Acl -LiteralPath $y.FullName).Sddl) { $why = 'Permissions' }
  if ($why) { [pscustomobject]@{ Problem = $why; Path = $path; SourceSize = $x.Length; DestinationSize = $y.Length } }
}
