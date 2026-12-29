# Read-only / Solo lectura. Finds programs and settings that use EWS / Busca programas y configuraciones que usan EWS.
# Add the folders of your own programs / Añade las carpetas de tus programas: -Path D:\Apps, E:\Scripts
param([string[]]$Path = @("$env:SystemDrive\inetpub", "$env:SystemDrive\Scripts"))
$all = @($Path) + $env:ProgramFiles + ${env:ProgramFiles(x86)} | Where-Object { $_ -and (Test-Path $_) } | Select-Object -Unique
# 1. Microsoft's EWS library / La biblioteca EWS de Microsoft
$all | ForEach-Object { Get-ChildItem $_ -Recurse -File -Filter 'Microsoft.Exchange.WebServices*.dll' -ErrorAction SilentlyContinue } | Select-Object FullName, LastWriteTime
# 2. Settings and scripts that name EWS / Configuraciones y scripts que nombran EWS
$Path | Where-Object { Test-Path $_ } | ForEach-Object {
  Get-ChildItem $_ -Recurse -File -Include *.config, *.ps1, *.psm1, *.json, *.xml, *.ini, *.vbs -ErrorAction SilentlyContinue
} | Where-Object {
  $_.Length -lt 5MB -and (Select-String -LiteralPath $_.FullName -Pattern 'EWS/Exchange\.asmx|Microsoft\.Exchange\.WebServices|full_access_as_app' -Quiet -ErrorAction SilentlyContinue)
} | Select-Object FullName, LastWriteTime
