<#
.SYNOPSIS
  Lists what a Windows Server uses today that Windows Server 2028 (preview) removes or deprecates.
.DESCRIPTION
  Read-only: changes nothing and sends nothing. Run it in Windows PowerShell 5.1 as administrator.
  Source: https://learn.microsoft.com/windows-server/get-started/removed-deprecated-features-windows-server
  Consola Abierta - https://consolaabierta.com
.EXAMPLE
  .\Get-WindowsServer2028Readiness.ps1 | Format-Table -AutoSize -Wrap
.EXAMPLE
  .\Get-WindowsServer2028Readiness.ps1 -ScriptPath D:\Scripts | Export-Csv .\ws2028.csv -NoTypeInformation -Encoding UTF8
#>
[CmdletBinding()]
param(
    # Optional folders to search for scripts that call VBScript or WMIC.
    [string[]]$ScriptPath = @()
)

function New-Finding($Item, $Change, $Status, $Detail) {
    [pscustomobject]@{ Computer = $env:COMPUTERNAME; Item = $Item; Change = $Change; Status = $Status; Detail = $Detail }
}

$features = @{}
$canReadFeatures = [bool](Get-Command Get-WindowsFeature -ErrorAction SilentlyContinue)
if ($canReadFeatures) {
    try { Get-WindowsFeature -ErrorAction Stop | ForEach-Object { $features[$_.Name] = $_.InstallState } }
    catch { $canReadFeatures = $false }
}

$roles = @(
    @('WSUS',                 'Removed',    'UpdateServices'),
    @('WINS',                 'Removed',    'WINS'),
    @('SMBv1',                'Removed',    'FS-SMB1'),
    @('DirectAccess and VPN', 'Partly removed', 'DirectAccess-VPN'),
    @('.NET Framework 3.5',   'Not in the box', 'NET-Framework-Core'),
    @('WDS',                  'Deprecated', 'WDS'),
    @('BranchCache',          'Deprecated', 'BranchCache')
)
foreach ($role in $roles) {
    $name = $role[2]
    if (-not $canReadFeatures) { New-Finding $role[0] $role[1] 'Unknown' 'Get-WindowsFeature is not available here'; continue }
    if (-not $features.ContainsKey($name)) { New-Finding $role[0] $role[1] 'Not present' "Feature $name does not exist on this version"; continue }
    if ("$($features[$name])" -eq 'Installed') { New-Finding $role[0] $role[1] 'In use' "Feature $name is installed" }
    else { New-Finding $role[0] $role[1] 'Not installed' "Feature $name is $($features[$name])" }
}

# Windows Server 2028 needs UEFI to start.
$firmware = "$env:firmware_type"
if (-not $firmware) { $firmware = "$((Get-ComputerInfo -Property BiosFirmwareType -ErrorAction SilentlyContinue).BiosFirmwareType)" }
if ($firmware -match 'uefi') { New-Finding 'Legacy BIOS boot' 'Removed' 'Not in use' 'This server boots with UEFI' }
elseif ($firmware -match 'legacy|bios') { New-Finding 'Legacy BIOS boot' 'Removed' 'In use' 'This server boots in BIOS mode' }
else { New-Finding 'Legacy BIOS boot' 'Removed' 'Unknown' 'Firmware type could not be read' }

# Scheduled tasks that call something on its way out.
$patterns = [ordered]@{
    'VBScript'                = @('Removed',    '(?i)\b[cw]script(\.exe)?\b|\.vbs\b')
    'WMIC'                    = @('Removed',    '(?i)\bwmic(\.exe)?\b')
    'Windows PowerShell 5.1'  = @('Deprecated', '(?i)\bpowershell(\.exe)?\b')
}
$tasks = @(Get-ScheduledTask -ErrorAction SilentlyContinue | Where-Object { $_.TaskPath -notlike '\Microsoft\*' })
foreach ($name in $patterns.Keys) {
    $hits = @($tasks | Where-Object {
        $line = ($_.Actions | ForEach-Object { "$($_.Execute) $($_.Arguments)" }) -join ' '
        $line -match $patterns[$name][1]
    })
    if ($hits.Count) {
        foreach ($task in $hits) { New-Finding "$name (scheduled task)" $patterns[$name][0] 'In use' "$($task.TaskPath)$($task.TaskName)" }
    }
    else { New-Finding "$name (scheduled task)" $patterns[$name][0] 'Not found' "$($tasks.Count) tasks checked, Windows' own tasks left out" }
}

foreach ($folder in $ScriptPath) {
    if (-not (Test-Path -LiteralPath $folder)) { New-Finding 'Scripts' 'Check' 'Unknown' "Folder not found: $folder"; continue }
    $files = @(Get-ChildItem -LiteralPath $folder -Recurse -File -ErrorAction SilentlyContinue |
        Where-Object { $_.Extension -in '.vbs', '.wsf', '.cmd', '.bat', '.ps1' })
    foreach ($file in $files) {
        if ($file.Extension -in '.vbs', '.wsf') { New-Finding 'VBScript (file)' 'Removed' 'In use' $file.FullName; continue }
        if (Select-String -LiteralPath $file.FullName -Pattern $patterns['VBScript'][1] -Quiet) { New-Finding 'VBScript (called from)' 'Removed' 'In use' $file.FullName }
        if (Select-String -LiteralPath $file.FullName -Pattern $patterns['WMIC'][1] -Quiet) { New-Finding 'WMIC (called from)' 'Removed' 'In use' $file.FullName }
    }
}
