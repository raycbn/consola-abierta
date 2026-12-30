# Cleans old logs and restarts the service / Borra registros antiguos y reinicia el servicio
param($LogPath, $Days = 30)
$ErrorActionPreference = "SilentlyContinue"
$os = Get-WmiObject Win32_OperatingSystem
Remove-Item "$LogPath\*" -Recurse -Force | Where-Object { $_.LastWriteTime -lt (Get-Date).AddDays(-$Days) }
Restart-Service W3SVC -Force
Write-Host "Done on $($os.CSName)"
