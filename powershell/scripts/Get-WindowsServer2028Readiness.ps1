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

function Write-Finding {
    param([string]$Item, [string]$Change, [string]$Status, [string]$Detail)
    [pscustomobject]@{
        Computer = $env:COMPUTERNAME
        Item     = $Item
        Change   = $Change
        Status   = $Status
        Detail   = $Detail
    }
}

# Roles and features
$roles = @(
    [pscustomobject]@{ Item = 'WSUS'; Change = 'Removed'; Feature = 'UpdateServices' }
    [pscustomobject]@{ Item = 'WINS'; Change = 'Removed'; Feature = 'WINS' }
    [pscustomobject]@{ Item = 'SMBv1'; Change = 'Removed'; Feature = 'FS-SMB1' }
    [pscustomobject]@{ Item = 'DirectAccess and VPN'; Change = 'Partly removed'; Feature = 'DirectAccess-VPN' }
    [pscustomobject]@{ Item = '.NET Framework 3.5'; Change = 'Not in the box'; Feature = 'NET-Framework-Core' }
    [pscustomobject]@{ Item = 'WDS'; Change = 'Deprecated'; Feature = 'WDS' }
    [pscustomobject]@{ Item = 'BranchCache'; Change = 'Deprecated'; Feature = 'BranchCache' }
)

$installState = @{}
try { Get-WindowsFeature -ErrorAction Stop | ForEach-Object { $installState[$_.Name] = "$($_.InstallState)" } }
catch { $installState = $null }

foreach ($role in $roles) {
    $feature = $role.Feature
    if ($null -eq $installState) {
        $status = 'Unknown'
        $detail = 'Get-WindowsFeature is not available here'
    }
    elseif (-not $installState.ContainsKey($feature)) {
        $status = 'Not present'
        $detail = "Feature $feature does not exist on this version"
    }
    elseif ($installState[$feature] -eq 'Installed') {
        $status = 'In use'
        $detail = "Feature $feature is installed"
    }
    else {
        $status = 'Not installed'
        $detail = "Feature $feature is $($installState[$feature])"
    }
    Write-Finding -Item $role.Item -Change $role.Change -Status $status -Detail $detail
}

# Windows Server 2028 needs UEFI to start.
$firmware = "$env:firmware_type"
if (-not $firmware) { $firmware = "$((Get-ComputerInfo -Property BiosFirmwareType -ErrorAction SilentlyContinue).BiosFirmwareType)" }
$boot = switch -Regex ($firmware) {
    'uefi' { @{ Status = 'Not in use'; Detail = 'This server boots with UEFI' }; break }
    'legacy|bios' { @{ Status = 'In use'; Detail = 'This server boots in BIOS mode' }; break }
    default { @{ Status = 'Unknown'; Detail = 'Firmware type could not be read' } }
}
Write-Finding -Item 'Legacy BIOS boot' -Change 'Removed' @boot

# Scheduled tasks that call something on its way out
$callers = [ordered]@{
    'VBScript'               = @{ Change = 'Removed'; Pattern = '(?i)\b[cw]script(\.exe)?\b|\.vbs\b' }
    'WMIC'                   = @{ Change = 'Removed'; Pattern = '(?i)\bwmic(\.exe)?\b' }
    'Windows PowerShell 5.1' = @{ Change = 'Deprecated'; Pattern = '(?i)\bpowershell(\.exe)?\b' }
}
$tasks = @(Get-ScheduledTask -ErrorAction SilentlyContinue | Where-Object { $_.TaskPath -notlike '\Microsoft\*' })

foreach ($name in $callers.Keys) {
    $caller = $callers[$name]
    $matching = @($tasks | Where-Object {
            $commands = $_.Actions | ForEach-Object { "$($_.Execute) $($_.Arguments)" }
            ($commands -join ' ') -match $caller.Pattern
        })

    foreach ($task in $matching) {
        Write-Finding -Item "$name (scheduled task)" -Change $caller.Change -Status 'In use' -Detail "$($task.TaskPath)$($task.TaskName)"
    }
    if (-not $matching.Count) {
        Write-Finding -Item "$name (scheduled task)" -Change $caller.Change -Status 'Not found' -Detail "$($tasks.Count) tasks checked, Windows' own tasks left out"
    }
}

# Script files
foreach ($folder in $ScriptPath) {
    if (-not (Test-Path -LiteralPath $folder)) {
        Write-Finding -Item 'Scripts' -Change 'Check' -Status 'Unknown' -Detail "Folder not found: $folder"
        continue
    }

    $files = Get-ChildItem -LiteralPath $folder -Recurse -File -ErrorAction SilentlyContinue
    foreach ($file in $files | Where-Object Extension -In '.vbs', '.wsf') {
        Write-Finding -Item 'VBScript (file)' -Change 'Removed' -Status 'In use' -Detail $file.FullName
    }
    foreach ($file in $files | Where-Object Extension -In '.cmd', '.bat', '.ps1') {
        foreach ($name in 'VBScript', 'WMIC') {
            if (Select-String -LiteralPath $file.FullName -Pattern $callers[$name].Pattern -Quiet) {
                Write-Finding -Item "$name (called from)" -Change 'Removed' -Status 'In use' -Detail $file.FullName
            }
        }
    }
}
