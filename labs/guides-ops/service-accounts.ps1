# Read-only / Solo lectura. Where named accounts are used on this server: services, scheduled tasks and IIS application pools.
$builtin = '^(?:NT AUTHORITY|NT SERVICE|BUILTIN|IIS APPPOOL|Font Driver Host|Window Manager)\\|^(?:LocalSystem|SYSTEM|LOCAL SERVICE|NETWORK SERVICE|INTERACTIVE|Users|Usuarios|Administrators|Administradores|Authenticated Users|Everyone|S-1-5-(?:4|11|18|19|20|32-\d+))$|^$'
$out = New-Object System.Collections.Generic.List[object]
Get-CimInstance Win32_Service | Where-Object { "$($_.StartName)" -notmatch $builtin } | ForEach-Object { $out.Add([pscustomobject]@{ Server = $env:COMPUTERNAME; Account = $_.StartName; Type = 'Service'; Name = $_.Name; Active = $_.State -eq 'Running'; LastRun = $null }) }
Get-ScheduledTask | Where-Object { "$($_.Principal.UserId)" -notmatch $builtin -and $_.TaskPath -notlike '\Microsoft\*' } | ForEach-Object {
  $last = (Get-ScheduledTaskInfo $_).LastRunTime
  $out.Add([pscustomobject]@{ Server = $env:COMPUTERNAME; Account = $_.Principal.UserId; Type = 'Scheduled task'; Name = $_.TaskPath + $_.TaskName; Active = $_.State -ne 'Disabled'; LastRun = if ($last -and $last.Year -gt 2000) { $last } })
}
$config = "$env:SystemRoot\System32\inetsrv\config\applicationHost.config"
if (Test-Path $config) {
  # The account only; the password in this file is never read into the result.
  ([xml](Get-Content $config -Raw)).SelectNodes('//applicationPools/add[processModel/@userName]') | ForEach-Object { $out.Add([pscustomobject]@{ Server = $env:COMPUTERNAME; Account = $_.processModel.userName; Type = 'IIS pool'; Name = $_.name; Active = $_.autoStart -ne 'false'; LastRun = $null }) }
}
$out | Sort-Object Account, Type, Name
