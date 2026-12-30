# Read-only / Solo lectura. Accounts that look like service accounts and carry risk: an SPN or a password that never expires.
param([int]$StaleDays = 180)
$search = New-Object System.DirectoryServices.DirectorySearcher("(&(objectCategory=person)(objectClass=user)(!(userAccountControl:1.2.840.113556.1.4.803:=2))(!(sAMAccountName=krbtgt))(|(servicePrincipalName=*)(userAccountControl:1.2.840.113556.1.4.803:=65536)))")
$search.PageSize = 500
$null = $search.PropertiesToLoad.AddRange([string[]]('samaccountname', 'pwdlastset', 'lastlogontimestamp', 'serviceprincipalname', 'useraccountcontrol', 'admincount'))
$when = { param($v) if ($v.Count -and [long]$v[0] -gt 0) { [datetime]::FromFileTime([long]$v[0]) } }
$search.FindAll() | ForEach-Object {
  $p = $_.Properties; $last = & $when $p['lastlogontimestamp']; $set = & $when $p['pwdlastset']
  [pscustomobject]@{ Account = [string]$p['samaccountname'][0]; LastLogon = $last; Stale = -not $last -or $last -lt (Get-Date).AddDays(-$StaleDays); PasswordAgeDays = if ($set) { ((Get-Date) - $set).Days }; Spn = $p['serviceprincipalname'].Count; NeverExpires = [bool]([int]$p['useraccountcontrol'][0] -band 65536); Privileged = [bool]($p['admincount'].Count -and $p['admincount'][0] -eq 1) }
} | Sort-Object @{ e = 'Stale'; Descending = $true }, LastLogon
