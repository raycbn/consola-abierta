<#
.SYNOPSIS
    ES: Inventario de WSUS de solo lectura. EN: Read-only WSUS inventory.
.DESCRIPTION
    ES: Consulta un servidor WSUS y guarda archivos CSV y JSON en una carpeta local.
        No aprueba, rechaza, limpia ni sincroniza nada, y no envia datos a ningun sitio.
        En una jerarquia, ejecutalo en cada servidor WSUS.
    EN: Queries a WSUS server and writes CSV and JSON files to a local folder.
        It does not approve, decline, clean up or synchronise anything, and sends no data.
        In a hierarchy, run it against every WSUS server.
.PARAMETER OutputPath
    ES: Carpeta de destino. EN: Target folder.
.PARAMETER StaleDays
    ES: Dias sin contacto para avisar. EN: Days without contact before a warning.
.PARAMETER Pseudonymize
    ES: Sustituye nombres e IP por codigos. El mapa queda en private-map.csv: no lo compartas.
    EN: Replaces names and IPs with codes. The map stays in private-map.csv: do not share it.
.EXAMPLE
    .\Get-WsusInventory.ps1 -OutputPath C:\Temp\wsus -Pseudonymize
.NOTES
    Windows PowerShell 5.1. Requires the WSUS console and the WSUS Reporters or WSUS Administrators role.
    https://consolaabierta.com/es/recursos/inventario-wsus-powershell/
#>
[CmdletBinding()]
param(
    [string]$ServerName = 'localhost',
    [int]$Port = 8530,
    [switch]$UseSsl,
    [string]$OutputPath = (Join-Path (Get-Location) ('wsus-inventory-' + (Get-Date -Format 'yyyyMMdd-HHmmss'))),
    [ValidateRange(1, 3650)][int]$StaleDays = 30,
    [switch]$Pseudonymize
)
Set-StrictMode -Version 2.0
$ErrorActionPreference = 'Stop'

$api = Join-Path $env:ProgramFiles 'Update Services\Api\Microsoft.UpdateServices.Administration.dll'
if (Test-Path $api) { Add-Type -Path $api }
else { Add-Type -AssemblyName 'Microsoft.UpdateServices.Administration, Version=4.0.0.0, Culture=neutral, PublicKeyToken=31bf3856ad364e35' }
$wsus = [Microsoft.UpdateServices.Administration.AdminProxy]::GetUpdateServer($ServerName, [bool]$UseSsl, $Port)

$map = @{}
function Get-Code {
    param([string]$Kind, [string]$Value)
    if (-not $Pseudonymize -or [string]::IsNullOrEmpty($Value)) { return $Value }
    $key = "$Kind|$($Value.ToLowerInvariant())"
    if (-not $map.ContainsKey($key)) {
        $number = 1 + @($map.Values | Where-Object { $_.Kind -eq $Kind }).Count
        $map[$key] = [pscustomobject]@{ Kind = $Kind; Code = '{0}-{1:0000}' -f $Kind, $number; Original = $Value }
    }
    $map[$key].Code
}
# WSUS returns UTC. DateTime.MinValue means "never".
function Get-Date8601 {
    param($Value)
    if ($null -eq $Value -or $Value -le [datetime]'1900-01-01') { return '' }
    ([datetime]$Value).ToString('yyyy-MM-ddTHH:mm:ssZ')
}
function Export-Table {
    param($Rows, [string]$Name, [string[]]$Columns)
    $file = Join-Path $OutputPath $Name
    if (@($Rows).Count) { $Rows | Select-Object $Columns | Export-Csv $file -NoTypeInformation -Encoding UTF8 }
    else { Set-Content $file (($Columns | ForEach-Object { '"' + $_ + '"' }) -join ',') -Encoding UTF8 }
}

New-Item -ItemType Directory -Path $OutputPath -Force | Out-Null
$now = [datetime]::UtcNow
$findings = [Collections.Generic.List[object]]::new()
function Add-Finding {
    param([string]$Type, [string]$Subject, [string]$Detail)
    $findings.Add([pscustomobject]@{ Type = $Type; Subject = $Subject; Detail = $Detail })
}

# Server
$config = $wsus.GetConfiguration()
$sync = $wsus.GetSubscription().GetLastSynchronizationInfo()
$role = if ($config.IsReplicaServer) { 'Replica' } elseif ($config.SyncFromMicrosoftUpdate) { 'Root' } else { 'Autonomous downstream' }
$server = [pscustomobject]@{
    Server             = Get-Code 'SERVER' $wsus.Name
    WsusVersion        = $wsus.Version.ToString()
    Role               = $role
    Upstream           = if ($config.SyncFromMicrosoftUpdate) { 'Microsoft Update' } else { Get-Code 'SERVER' $config.UpstreamWsusServerName }
    InternalDatabase   = [bool]$wsus.GetDatabaseConfiguration().IsUsingWindowsInternalDatabase
    UsesSsl            = [bool]$wsus.IsConnectionSecureForApiRemoting
    LastSyncEndUtc     = if ($sync) { Get-Date8601 $sync.EndTime } else { '' }
    LastSyncResult     = if ($sync) { $sync.Result.ToString() } else { 'NeverRun' }
}
if ($server.LastSyncResult -ne 'Succeeded') { Add-Finding -Type 'SyncNotSuccessful' -Subject $server.Server -Detail $server.LastSyncResult }

# Downstream servers
$downstream = @(
    $wsus.GetDownstreamServers() | ForEach-Object {
        [pscustomobject]@{
            Server      = Get-Code 'SERVER' $_.FullDomainName
            IsReplica   = $_.IsReplica
            WsusVersion = [string]$_.Version
            LastSyncUtc = Get-Date8601 $_.LastSyncTime
        }
    }
)

# Groups
$groupNames = @{}
$groups = @(
    $wsus.GetComputerTargetGroups() | ForEach-Object {
        $groupNames[$_.Id] = Get-Code 'GROUP' $_.Name
        $count = @($_.GetComputerTargets()).Count
        if ($count -eq 0) { Add-Finding -Type 'EmptyGroup' -Subject $groupNames[$_.Id] -Detail '' }
        [pscustomobject]@{ GroupId = $_.Id; Group = $groupNames[$_.Id]; Computers = $count }
    }
)

# Computers, with counts for approved updates only
$updateScope = [Microsoft.UpdateServices.Administration.UpdateScope]::new()
$updateScope.ApprovedStates = [Microsoft.UpdateServices.Administration.ApprovedStates]::LatestRevisionApproved
$computerScope = [Microsoft.UpdateServices.Administration.ComputerTargetScope]::new()
$summaries = @{}
foreach ($item in $wsus.GetSummariesPerComputerTarget($updateScope, $computerScope)) { $summaries[$item.ComputerTargetId] = $item }
$computers = @(
    $wsus.GetComputerTargets($computerScope) | ForEach-Object {
        $counts = $summaries[$_.Id]
        $name = Get-Code 'PC' $_.FullDomainName
        $contact = [datetime]$_.LastSyncTime
        if ($contact -le [datetime]'1900-01-01') { Add-Finding -Type 'NeverContacted' -Subject $name -Detail '' }
        elseif (($now - $contact).TotalDays -gt $StaleDays) { Add-Finding -Type 'NoRecentContact' -Subject $name -Detail (Get-Date8601 $contact) }
        [pscustomobject]@{
            Computer          = $name
            IPAddress         = Get-Code 'IP' ([string]$_.IPAddress)
            OperatingSystem   = $_.OSDescription
            ClientVersion     = [string]$_.ClientVersion
            Groups            = (@($_.ComputerTargetGroupIds | ForEach-Object { $groupNames[$_] }) | Sort-Object) -join '; '
            LastContactUtc    = Get-Date8601 $_.LastSyncTime
            LastReportUtc     = Get-Date8601 $_.LastReportedStatusTime
            ApprovedInstalled = if ($counts) { $counts.InstalledCount + $counts.InstalledPendingRebootCount } else { '' }
            ApprovedPending   = if ($counts) { $counts.NotInstalledCount + $counts.DownloadedCount } else { '' }
            ApprovedFailed    = if ($counts) { $counts.FailedCount } else { '' }
            ApprovedUnknown   = if ($counts) { $counts.UnknownCount } else { '' }
        }
    }
)
$computers | Group-Object Computer | Where-Object Count -GT 1 | ForEach-Object { Add-Finding -Type 'DuplicateName' -Subject $_.Name -Detail ([string]$_.Count) }

# Approvals. The administrator's name is left out on purpose.
$approvals = @(
    foreach ($update in $wsus.GetUpdates($updateScope)) {
        foreach ($approval in $update.GetUpdateApprovals()) {
            [pscustomobject]@{
                UpdateId       = $update.Id.UpdateId
                Title          = $update.Title
                KB             = (@($update.KnowledgebaseArticles) -join '; ')
                Classification = $update.UpdateClassificationTitle
                Group          = $groupNames[$approval.ComputerTargetGroupId]
                Action         = $approval.Action.ToString()
                ApprovedUtc    = Get-Date8601 $approval.CreationDate
                DeadlineUtc    = if ($approval.Deadline -ge [datetime]'9999-01-01') { '' } else { Get-Date8601 $approval.Deadline }
            }
        }
    }
)

$tables = @(
    @{ Name = 'server.csv'; Rows = @($server); Columns = 'Server', 'WsusVersion', 'Role', 'Upstream', 'InternalDatabase', 'UsesSsl', 'LastSyncEndUtc', 'LastSyncResult' }
    @{ Name = 'downstream.csv'; Rows = $downstream; Columns = 'Server', 'IsReplica', 'WsusVersion', 'LastSyncUtc' }
    @{ Name = 'groups.csv'; Rows = $groups; Columns = 'GroupId', 'Group', 'Computers' }
    @{ Name = 'computers.csv'; Rows = $computers; Columns = 'Computer', 'IPAddress', 'OperatingSystem', 'ClientVersion', 'Groups', 'LastContactUtc', 'LastReportUtc', 'ApprovedInstalled', 'ApprovedPending', 'ApprovedFailed', 'ApprovedUnknown' }
    @{ Name = 'approvals.csv'; Rows = $approvals; Columns = 'UpdateId', 'Title', 'KB', 'Classification', 'Group', 'Action', 'ApprovedUtc', 'DeadlineUtc' }
    @{ Name = 'warnings.csv'; Rows = $findings.ToArray(); Columns = 'Type', 'Subject', 'Detail' }
)
if ($Pseudonymize) {
    $tables += @{ Name = 'private-map.csv'; Rows = @($map.Values | Sort-Object -Property Kind, Code); Columns = 'Kind', 'Code', 'Original' }
}
foreach ($table in $tables) { Export-Table @table }

$summary = [ordered]@{
    schema = 1
    generatedUtc = Get-Date8601 $now
    pseudonymized = [bool]$Pseudonymize
    staleDays = $StaleDays
    server = $server
    counts = [ordered]@{ computers = $computers.Count; groups = $groups.Count; downstream = $downstream.Count; approvals = $approvals.Count; warnings = $findings.Count }
}
$summary | ConvertTo-Json -Depth 5 | Set-Content (Join-Path $OutputPath 'summary.json') -Encoding UTF8
[pscustomobject]$summary.counts
Write-Host "Files written to: $OutputPath"
