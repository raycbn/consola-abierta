$ErrorActionPreference = 'Stop'; "### $((Get-CimInstance Win32_OperatingSystem).Caption)"
Install-WindowsFeature UpdateServices -IncludeManagementTools | Out-Null; New-Item -ItemType Directory C:\WSUS -Force | Out-Null
& "$env:ProgramFiles\Update Services\Tools\wsusutil.exe" postinstall CONTENT_DIR=C:\WSUS | Select-Object -Last 1; Import-Module UpdateServices, WebAdministration
$wsus = Get-WsusServer -Name localhost -PortNumber 8530
"pool defaults:"; $pool = 'IIS:\AppPools\WsusPool'; "queue $((Get-Item $pool).queueLength) private $((Get-ItemProperty $pool recycling.periodicrestart.privateMemory).Value) idle $((Get-ItemProperty $pool processModel.idleTimeout).Value) ping $((Get-ItemProperty $pool processModel.pingingEnabled).Value) recycle $((Get-ItemProperty $pool recycling.periodicRestart.time).Value) failure $((Get-ItemProperty $pool failure.rapidFailProtection).Value)"
& "$PSScriptRoot\wsus-health.ps1" | Format-List | Out-String
"cleanup, one step at a time:"
foreach ($step in 'DeclineSupersededUpdates', 'DeclineExpiredUpdates', 'CleanupObsoleteUpdates', 'CompressUpdates', 'CleanupObsoleteComputers', 'CleanupUnneededContentFiles') { $p = @{ UpdateServer = $wsus; $step = $true }; $t = Get-Date; "$step -> $(Invoke-WsusServerCleanup @p) ($([int]((Get-Date) - $t).TotalSeconds)s)" }
$pipe = 'np:\\.\pipe\MICROSOFT##WID\tsql\query'; $c = New-Object Data.SqlClient.SqlConnection "Server=$pipe;Database=SUSDB;Integrated Security=true"; $c.Open(); "SUSDB open: $($c.State) $($c.ServerVersion)"
function Q($sql) { $k = $c.CreateCommand(); $k.CommandText = $sql; $k.CommandTimeout = 600; $k.ExecuteScalar() }
"indexes named in the maintenance article: $(Q "SELECT COUNT(*) FROM sys.indexes WHERE name IN ('nclLocalizedPropertyID','nclSupercededUpdateID')")"
$null = Q (Get-Content "$PSScriptRoot\wsus-index.sql" -Raw); "indexes after: $(Q "SELECT COUNT(*) FROM sys.indexes WHERE name IN ('nclLocalizedPropertyID','nclSupercededUpdateID')")"; $null = Q 'EXEC sp_updatestats'; 'stats updated'
$null = Q (Get-Content "$PSScriptRoot\wsus-index.sql" -Raw); 'index script can run twice'
