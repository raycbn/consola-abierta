<#
.SYNOPSIS
    Lists the clients that have tried to connect with SMBv1.
.DESCRIPTION
    Read-only. Groups event 3000 of the SMB server audit log by client.
    Auditing has to be on first: Set-SmbServerConfiguration -AuditSmb1Access $true
    Consola Abierta - https://consolaabierta.com
.EXAMPLE
    .\Get-Smb1Client.ps1 | Format-Table -AutoSize
#>
[CmdletBinding()]
param()

$filter = @{
    LogName = 'Microsoft-Windows-SMBServer/Audit'
    Id      = 3000
}

Get-WinEvent -FilterHashtable $filter -ErrorAction SilentlyContinue |
    Group-Object -Property { [string]$_.Properties[0].Value } |
    ForEach-Object {
        [pscustomobject]@{
            Client = $_.Name
            Count  = $_.Count
            Last   = ($_.Group | Measure-Object -Property TimeCreated -Maximum).Maximum
        }
    } |
    Sort-Object -Property Last -Descending
