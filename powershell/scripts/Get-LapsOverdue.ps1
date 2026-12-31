<#
.SYNOPSIS
    Lists the active computers of the domain whose LAPS password is missing or overdue.
.DESCRIPTION
    Read-only. It reads the expiration date, never the password. Domain controllers, disabled accounts
    and the virtual names of clusters are left out. Works with Windows LAPS and with the older LAPS.
    Consola Abierta - https://consolaabierta.com
.PARAMETER ActiveDays
    Only computers that have signed in to the domain in this many days.
.PARAMETER GraceDays
    Days after the expiration date before a password counts as overdue.
.EXAMPLE
    .\Get-LapsOverdue.ps1 | Where-Object Status -ne 'OK'
#>
[CmdletBinding()]
param(
    [ValidateRange(1, 3650)][int]$ActiveDays = 30,
    [ValidateRange(0, 365)][int]$GraceDays = 2
)

$since = (Get-Date).AddDays(-$ActiveDays).ToFileTimeUtc()
$filter = "(&(objectCategory=computer)(operatingSystem=Windows*)(!(userAccountControl:1.2.840.113556.1.4.803:=2))(!(userAccountControl:1.2.840.113556.1.4.803:=8192))(!(servicePrincipalName=MSClusterVirtualServer/*))(lastLogonTimestamp>=$since))"
$attributes = 'name', 'operatingSystem', 'msLAPS-PasswordExpirationTime', 'ms-Mcs-AdmPwdExpirationTime'
$overdueBefore = (Get-Date).ToUniversalTime().AddDays(-$GraceDays)

$searcher = [System.DirectoryServices.DirectorySearcher]::new($filter)
$searcher.PageSize = 500
$searcher.PropertiesToLoad.AddRange([string[]]$attributes)

$searcher.FindAll() | ForEach-Object {
    $properties = $_.Properties
    $windowsLaps = $properties['mslaps-passwordexpirationtime']
    $legacyLaps = $properties['ms-mcs-admpwdexpirationtime']

    $store = 'None'
    $expires = $null
    if ($windowsLaps.Count) {
        $store = 'Windows LAPS'
        $expires = [datetime]::FromFileTimeUtc([long]$windowsLaps[0])
    }
    elseif ($legacyLaps.Count) {
        $store = 'Legacy LAPS'
        $expires = [datetime]::FromFileTimeUtc([long]$legacyLaps[0])
    }

    $status = 'OK'
    if (-not $expires) { $status = 'NoPassword' }
    elseif ($expires -lt $overdueBefore) { $status = 'Overdue' }

    [pscustomobject]@{
        Computer = [string]$properties['name'][0]
        System   = [string]$properties['operatingsystem'][0]
        Store    = $store
        Expires  = $expires
        Status   = $status
    }
} | Sort-Object -Property Status, Computer
