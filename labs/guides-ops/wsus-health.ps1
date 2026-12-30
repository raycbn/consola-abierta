# Read-only / Solo lectura. Run on the WSUS server as administrator. What usually makes WSUS slow, in one look.
$wsus = Get-WsusServer
$scope = New-Object Microsoft.UpdateServices.Administration.UpdateScope
Import-Module WebAdministration
$pool = 'IIS:\AppPools\WsusPool'; $s = $wsus.GetStatus(); $sync = $wsus.GetSubscription().GetLastSynchronizationInfo()
$clients = New-Object Microsoft.UpdateServices.Administration.ComputerTargetScope; $clients.ToLastReportedStatusTime = (Get-Date).AddDays(-30)
$drive = (Get-Item $wsus.GetConfiguration().LocalContentCachePath -ErrorAction SilentlyContinue).PSDrive
[pscustomobject]@{
  Updates = $s.UpdateCount; Declined = $s.DeclinedUpdateCount; ExpiredNotDeclined = $s.ExpiredUpdateCount
  Clients = $s.ComputerTargetCount; ClientsSilent30Days = $wsus.GetComputerTargetCount($clients)
  LastSync = $sync.EndTime; LastSyncResult = $sync.Result
  PoolState = (Get-WebAppPoolState WsusPool).Value; PoolQueue = (Get-Item $pool).queueLength
  PoolPrivateMemoryKB = (Get-ItemProperty $pool recycling.periodicrestart.privateMemory).Value
  FreeContentGB = if ($drive) { [math]::Round($drive.Free / 1GB, 1) }
}
