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
