# Read-only / Solo lectura. Who used SMBv1 / Quién ha usado SMBv1.
Get-WinEvent -FilterHashtable @{ LogName = 'Microsoft-Windows-SMBServer/Audit'; Id = 3000 } -ErrorAction SilentlyContinue |
  Group-Object { [string]$_.Properties[0].Value } |
  Select-Object @{ n = 'Client'; e = { $_.Name } }, Count,
    @{ n = 'Last'; e = { ($_.Group | Measure-Object TimeCreated -Maximum).Maximum } } |
  Sort-Object Last -Descending
