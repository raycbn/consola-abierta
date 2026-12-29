<#
Consola Abierta - version inventory / inventario de versiones
Read-only. Sends nothing. Solo lee y no envia nada.

This computer:   powershell -File .\inventory.ps1
Several servers: .\inventory.ps1 -ComputerName (Get-Content .\servers.txt)
Whole domain:    .\inventory.ps1 -FromActiveDirectory   (enabled servers active in the last 60 days / servidores activos)
Prints totals without server names. -WithNames adds them: keep that list to yourself.
#>
[CmdletBinding()]
param([string[]]$ComputerName, [switch]$WithNames, [switch]$FromActiveDirectory, [string]$SearchBase, [int]$ActiveDays = 60)

$read = {
  $os = Get-CimInstance Win32_OperatingSystem
  $cv = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion'
  $release = if ($os.ProductType -eq 1 -and $cv.DisplayVersion) { " $($cv.DisplayVersion)" } else { '' }
  $revision = if ($null -ne $cv.UBR) { ".$($cv.UBR)" } else { '' }
  "$($os.Caption.Trim())$release $($os.Version)$revision"

  $sql = 'HKLM:\SOFTWARE\Microsoft\Microsoft SQL Server'
  $names = Get-ItemProperty "$sql\Instance Names\SQL" -ErrorAction SilentlyContinue
  if ($names) {
    foreach ($p in $names.PSObject.Properties | Where-Object { $_.Name -notlike 'PS*' }) {
      $s = Get-ItemProperty "$sql\$($p.Value)\Setup" -ErrorAction SilentlyContinue
      if ($s) { "SQL Server $($s.PatchLevel) $($s.Edition)" }
    }
  }
  foreach ($f in Get-Item "$env:ProgramFiles\PowerShell\*\pwsh.exe" -ErrorAction SilentlyContinue) {
    "PowerShell $(($f.VersionInfo.ProductVersion -split '[ +]')[0])"
  }
  foreach ($d in Get-ChildItem "$env:ProgramFiles\dotnet\shared\Microsoft.NETCore.App" -Directory -ErrorAction SilentlyContinue) { ".NET $($d.Name)" }

  $installed = 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*', 'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*'
  Get-ItemProperty $installed -ErrorAction SilentlyContinue | ForEach-Object {
    if ($_.DisplayName -match '^Microsoft (Entra|Azure AD) Connect( Sync)?$') { "Entra Connect Sync $($_.DisplayVersion)" }
    elseif ($_.DisplayName -match '^Microsoft (Exchange Server (2016|2019|Subscription)|SharePoint Server (2016|2019|Subscription)|Office LTSC|System Center \d{4})') { $_.DisplayName }
  } | Select-Object -Unique
}

if ($FromActiveDirectory) {
  # Plain LDAP, so the ActiveDirectory module is not needed. It skips disabled accounts and clusters' virtual names.
  $root = if ($SearchBase) { [adsi]$SearchBase } else { [adsi]'' }
  $since = (Get-Date).AddDays(-$ActiveDays).ToFileTimeUtc()
  $search = New-Object System.DirectoryServices.DirectorySearcher($root, "(&(objectCategory=computer)(operatingSystem=*Server*)(!(userAccountControl:1.2.840.113556.1.4.803:=2))(!(servicePrincipalName=MSClusterVirtualServer/*))(lastLogonTimestamp>=$since))")
  $search.PageSize = 500
  $null = $search.PropertiesToLoad.AddRange([string[]]('dNSHostName', 'name'))
  $ComputerName = @($search.FindAll() | ForEach-Object { if ($_.Properties['dnshostname'].Count) { [string]$_.Properties['dnshostname'][0] } else { [string]$_.Properties['name'][0] } } | Sort-Object -Unique)
  if (-not $ComputerName) { throw 'No servers found in Active Directory / No hay servidores en Active Directory' }
  Write-Warning "$($ComputerName.Count) servers in Active Directory / servidores en Active Directory"
}
if ($ComputerName) {
  $found = Invoke-Command -ComputerName $ComputerName -ScriptBlock $read -ErrorAction SilentlyContinue -ErrorVariable failed |
    ForEach-Object { [pscustomobject]@{ Name = $_.PSComputerName; Line = [string]$_ } }
  $silent = @($ComputerName | Where-Object { $_ -notin @($found | ForEach-Object Name) })
  if ($silent.Count) { Write-Warning "$($silent.Count) not read / sin leer. They are missing from the list / faltan en la lista." }
} else {
  $found = & $read | ForEach-Object { [pscustomobject]@{ Name = $env:COMPUTERNAME; Line = [string]$_ } }
}
if ($WithNames) { $found | ForEach-Object { "$($_.Name), $($_.Line)" } }
else { $found | Group-Object Line | Sort-Object Name | ForEach-Object { "$($_.Count) x $($_.Name)" } }
