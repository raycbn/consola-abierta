# Read-only / Solo lectura. It never reads a password / Nunca lee una contraseña.
param([int]$ActiveDays = 30, [int]$GraceDays = 2)
$since = (Get-Date).AddDays(-$ActiveDays).ToFileTimeUtc()
$search = New-Object System.DirectoryServices.DirectorySearcher("(&(objectCategory=computer)(operatingSystem=Windows*)(!(userAccountControl:1.2.840.113556.1.4.803:=2))(!(userAccountControl:1.2.840.113556.1.4.803:=8192))(!(servicePrincipalName=MSClusterVirtualServer/*))(lastLogonTimestamp>=$since))")
$search.PageSize = 500
$null = $search.PropertiesToLoad.AddRange([string[]]('name', 'operatingSystem', 'msLAPS-PasswordExpirationTime', 'ms-Mcs-AdmPwdExpirationTime'))
$search.FindAll() | ForEach-Object {
  $p = $_.Properties
  $new = $p['mslaps-passwordexpirationtime']; $old = $p['ms-mcs-admpwdexpirationtime']
  $stamp = if ($new.Count) { $new[0] } elseif ($old.Count) { $old[0] }
  $expires = if ($stamp) { [datetime]::FromFileTimeUtc([long]$stamp) }
  [pscustomobject]@{
    Computer = [string]$p['name'][0]
    System   = [string]$p['operatingsystem'][0]
    Store    = if ($new.Count) { 'Windows LAPS' } elseif ($old.Count) { 'Legacy LAPS' } else { 'None' }
    Expires  = $expires
    Status   = if (-not $stamp) { 'NoPassword' } elseif ($expires -lt (Get-Date).ToUniversalTime().AddDays(-$GraceDays)) { 'Overdue' } else { 'OK' }
  }
} | Sort-Object Status, Computer
