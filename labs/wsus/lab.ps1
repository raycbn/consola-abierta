# Disposable lab: installs WSUS on a throwaway runner, then proves the inventory script only reads.
$ErrorActionPreference = 'Stop'
$script = Join-Path $PSScriptRoot '..\..\assets\resources\Get-WsusInventory.ps1' | Resolve-Path
"OS: $((Get-CimInstance Win32_OperatingSystem).Caption) $([Environment]::OSVersion.Version) | PS $($PSVersionTable.PSVersion)"

# 1. Static check: only allow method calls we know are read-only.
$errors = $null
$ast = [System.Management.Automation.Language.Parser]::ParseFile($script, [ref]$null, [ref]$errors)
if ($errors) { throw "Syntax: $errors" }
$allowed = 'GetUpdateServer','GetConfiguration','GetSubscription','GetLastSynchronizationInfo','GetDatabaseConfiguration','GetDownstreamServers','GetComputerTargetGroups','GetComputerTargets','GetSummariesPerComputerTarget','GetUpdates','GetUpdateApprovals','ToString','ToArray','ToLowerInvariant','ContainsKey','IsNullOrEmpty','Add'
# Constructors only make an object in memory, and only these three are expected.
$constructed = 'Collections.Generic.List[object]', 'Microsoft.UpdateServices.Administration.UpdateScope', 'Microsoft.UpdateServices.Administration.ComputerTargetScope'
$calls = $ast.FindAll({ $args[0] -is [System.Management.Automation.Language.InvokeMemberExpressionAst] }, $true) | Where-Object { -not ($_.Static -and $_.Member.Extent.Text -eq 'new' -and $_.Expression.Extent.Text.Trim('[', ']') -in $constructed.Trim('[', ']')) } | ForEach-Object { $_.Member.Extent.Text } | Sort-Object -Unique
$bad = $calls | Where-Object { $_ -notin $allowed }
if ($bad) { throw "Unexpected method calls: $bad" }
"Static check OK: $($calls -join ', ')"

# 2. Install WSUS with the internal database.
$t = Get-Date
$r = Install-WindowsFeature UpdateServices -IncludeManagementTools
"Install: $($r.Success) restart=$($r.RestartNeeded) $([int]((Get-Date)-$t).TotalSeconds)s"
New-Item -ItemType Directory C:\WSUS -Force | Out-Null
& "$env:ProgramFiles\Update Services\Tools\wsusutil.exe" postinstall CONTENT_DIR=C:\WSUS
if ($LASTEXITCODE) { Get-ChildItem $env:TEMP\*.tmp | Sort-Object LastWriteTime | Select-Object -Last 1 | Get-Content -Tail 30; throw "postinstall $LASTEXITCODE" }
"Postinstall OK $([int]((Get-Date)-$t).TotalSeconds)s"
Import-Module UpdateServices
$wsus = Get-WsusServer -Name localhost -PortNumber 8530
"WSUS $($wsus.Version)"

# 3. Inventory of an empty server.
$out = 'C:\lab'; & $script -OutputPath "$out\empty"

# 4. Metadata: categories, then one small product. No update files are downloaded.
$c = $wsus.GetConfiguration(); $c.AllUpdateLanguagesEnabled = $false; $c.SetEnabledUpdateLanguages('en'); $c.HostBinariesOnMicrosoftUpdate = $true; $c.OobeInitialized = $true; $c.TargetingMode = 'Server'; $c.Save()
$sub = $wsus.GetSubscription()
function Wait-Sync($max) { $end=(Get-Date).AddMinutes($max); do { Start-Sleep 15; $s=$sub.GetSynchronizationStatus() } while ($s -ne 'NotProcessing' -and (Get-Date) -lt $end); "Sync: $s / $($sub.GetLastSynchronizationInfo().Result) $($sub.GetLastSynchronizationInfo().Error)" }
$sub.StartSynchronizationForCategoryOnly(); Wait-Sync 40
"Categories: $(@($wsus.GetUpdateCategories()).Count)"
$titles = @($wsus.GetUpdateCategories() | ForEach-Object Title | Sort-Object -Unique); "Titles: $($titles -join ' | ')"
$p = @($wsus.GetUpdateCategories() | Where-Object { $_.Type -eq 'Product' -and $_.Title -in 'Microsoft Defender Antivirus','Windows Defender' })
if (-not $p) { throw 'Test product not found in the catalogue' }
"Product: $($p.Title)"
if ($p) {
  $pc = New-Object Microsoft.UpdateServices.Administration.UpdateCategoryCollection; $p | ForEach-Object { [void]$pc.Add($_) }; $sub.SetUpdateCategories($pc)
  $cc = New-Object Microsoft.UpdateServices.Administration.UpdateClassificationCollection; $wsus.GetUpdateClassifications() | Where-Object Title -in 'Definition Updates','Updates' | ForEach-Object { [void]$cc.Add($_) }; $sub.SetUpdateClassifications($cc)
  $sub.Save(); $sub.StartSynchronization(); Wait-Sync 30
}
"Updates: $($wsus.GetUpdateCount())"

# 5. Groups, approvals and this machine as a client of its own WSUS.
$g1 = $wsus.CreateComputerTargetGroup('Lab servers'); [void]$wsus.CreateComputerTargetGroup('Lab empty')
$k = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate'; New-Item "$k\AU" -Force | Out-Null
'WUServer','WUStatusServer' | ForEach-Object { Set-ItemProperty $k $_ 'http://localhost:8530' }; Set-ItemProperty "$k\AU" UseWUServer 1 -Type DWord; Set-ItemProperty "$k\AU" NoAutoUpdate 1 -Type DWord
Set-Service wuauserv -StartupType Manual; Restart-Service wuauserv -Force
$updates = @($wsus.GetUpdates() | Where-Object { -not $_.IsDeclined } | Select-Object -First 3)
foreach ($u in $updates) { try { if ($u.RequiresLicenseAgreementAcceptance) { $u.AcceptLicenseAgreement() }; [void]$u.Approve('Install', $g1, (Get-Date).AddDays(30)) } catch { "Approve: $($_.Exception.Message)" } }
try { $s=New-Object -ComObject Microsoft.Update.Session; $f=$s.CreateUpdateSearcher(); $f.ServerSelection=1; $x=$f.Search('IsInstalled=0'); "Client search: $($x.ResultCode) / $($x.Updates.Count)" } catch { "Client search failed: $($_.Exception.Message)" }
for ($i=0; $i -lt 12 -and -not @($wsus.GetComputerTargets()).Count; $i++) { Start-Sleep 10 }
$me = @($wsus.GetComputerTargets()); "Clients: $($me.Count)"; if ($me) { $g1.AddComputerTarget($me[0]) }

# 6. Same state before and after.
function Get-State { $h=[ordered]@{
  config = ($wsus.GetConfiguration() | Select-Object IsReplicaServer,SyncFromMicrosoftUpdate,UpstreamWsusServerName,TargetingMode,OobeInitialized | ConvertTo-Json -Compress)
  groups = (@($wsus.GetComputerTargetGroups() | ForEach-Object { "$($_.Id)|$($_.Name)|$(@($_.GetComputerTargets()).Count)" } | Sort-Object) -join "`n")
  clients = (@($wsus.GetComputerTargets() | ForEach-Object { "$($_.Id)|$($_.FullDomainName)" } | Sort-Object) -join "`n")
  updates = (@($wsus.GetUpdates() | ForEach-Object { "$($_.Id.UpdateId)|$($_.IsApproved)|$($_.IsDeclined)|$(@($_.GetUpdateApprovals()).Count)" } | Sort-Object) -join "`n")
  syncs = @($wsus.GetSubscription().GetSynchronizationHistory()).Count }; $h | ConvertTo-Json }
$before = Get-State
& $script -OutputPath "$out\plain"
& $script -OutputPath "$out\coded" -Pseudonymize
$after = Get-State
if ($before -ne $after) { throw 'State changed' }
'READ-ONLY CHECK: PASSED'

# 7. Output matches WSUS, and coded files do not leak the machine name.
$n = Import-Csv "$out\plain\computers.csv"; if (@($n).Count -ne $me.Count) { throw 'Computer count' }
$a = @(Import-Csv "$out\plain\approvals.csv"); $real = @($wsus.GetUpdates() | ForEach-Object { $_.GetUpdateApprovals() }).Count
"Approvals: file=$($a.Count) wsus=$real"; if ($a.Count -ne $real -or -not $a.Count) { throw 'Approval count' }
if (-not ($a | Where-Object { $_.Group -eq 'Lab servers' -and $_.DeadlineUtc })) { throw 'Approval details' }
$leak = Get-ChildItem "$out\coded" -Exclude private-map.csv | Select-String -SimpleMatch $env:COMPUTERNAME, 'Lab servers'
if ($leak) { $leak; throw 'Name leaked in coded output' }
'OUTPUT CHECK: PASSED'
Get-ChildItem $out -Recurse -File | Select-Object @{n='File';e={$_.FullName.Replace($out,'')}}, Length | Format-Table -AutoSize | Out-String
Get-ChildItem "$out\coded" -Exclude private-map.csv,approvals.csv | ForEach-Object { "--- $($_.Name)"; Get-Content $_.FullName | Select-Object -First 12 }
