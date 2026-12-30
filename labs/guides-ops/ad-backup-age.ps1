# Read-only / Solo lectura. Last backup of each Active Directory partition, as the domain itself records it.
param([int]$MaxDays = 7)
$domain = [System.DirectoryServices.ActiveDirectory.Domain]::GetCurrentDomain()
$context = New-Object System.DirectoryServices.ActiveDirectory.DirectoryContext('Domain', $domain.Name)
$dc = [System.DirectoryServices.ActiveDirectory.DomainController]::FindOne($context)
foreach ($partition in $dc.Partitions) {
  $signature = $dc.GetReplicationMetadata($partition)['dsaSignature']
  $when = if ($signature) { $signature.LastOriginatingChangeTime }
  [pscustomobject]@{ Partition = $partition; LastBackup = $when; Status = if (-not $when) { 'Never' } elseif ($when -lt (Get-Date).AddDays(-$MaxDays)) { 'Old' } else { 'OK' } }
}
