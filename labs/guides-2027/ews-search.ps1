# Read-only / Solo lectura. Finds programs and settings that use EWS / Busca programas y configuraciones que usan EWS.
param([string[]]$Path = @($env:ProgramFiles, ${env:ProgramFiles(x86)}, "$env:SystemDrive\inetpub", "$env:SystemDrive\Scripts"))
$Path | Where-Object { $_ -and (Test-Path $_) } | ForEach-Object {
  Get-ChildItem $_ -Recurse -File -Include 'Microsoft.Exchange.WebServices*.dll', *.config, *.ps1, *.psm1, *.json, *.xml, *.ini -ErrorAction SilentlyContinue
} | Where-Object {
  $_.Extension -eq '.dll' -or ($_.Length -lt 5MB -and
    (Select-String -LiteralPath $_.FullName -Pattern 'EWS/Exchange\.asmx|Microsoft\.Exchange\.WebServices|full_access_as_app' -Quiet -ErrorAction SilentlyContinue))
} | Select-Object FullName, LastWriteTime
