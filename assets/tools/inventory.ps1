<#
.SYNOPSIS
    Version inventory of Windows, SQL Server, PowerShell, .NET and other Microsoft products.
    Inventario de versiones de Windows, SQL Server, PowerShell, .NET y otros productos de Microsoft.
.DESCRIPTION
    Read-only. Sends nothing. / Solo lee y no envia nada.
    Prints totals without server names. -WithNames adds them: keep that list to yourself.
    Muestra totales sin nombres de servidor. -WithNames los anade: no compartas esa lista.
    Consola Abierta - https://consolaabierta.com
.PARAMETER ComputerName
    Servers to read through PowerShell remoting. / Servidores que se leen por PowerShell remoto.
.PARAMETER FromActiveDirectory
    Reads the enabled servers active in the domain in the last days. / Lee los servidores activos del dominio.
.EXAMPLE
    powershell -File .\inventory.ps1
.EXAMPLE
    .\inventory.ps1 -ComputerName (Get-Content .\servers.txt)
.EXAMPLE
    .\inventory.ps1 -FromActiveDirectory
#>
[CmdletBinding()]
param(
    [string[]]$ComputerName,
    [switch]$WithNames,
    [switch]$FromActiveDirectory,
    [string]$SearchBase,
    [int]$ActiveDays = 60
)

# Runs on every server, so it only uses what old versions of PowerShell already have.
$readVersions = {
    $system = Get-CimInstance -ClassName Win32_OperatingSystem
    $version = Get-ItemProperty -Path 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion'
    $isWorkstation = $system.ProductType -eq 1

    $release = ''
    if ($isWorkstation -and $version.DisplayVersion) { $release = " $($version.DisplayVersion)" }
    $revision = ''
    if ($null -ne $version.UBR) { $revision = ".$($version.UBR)" }
    "$($system.Caption.Trim())$release $($system.Version)$revision"

    $sqlRoot = 'HKLM:\SOFTWARE\Microsoft\Microsoft SQL Server'
    $instances = Get-ItemProperty -Path "$sqlRoot\Instance Names\SQL" -ErrorAction SilentlyContinue
    if ($instances) {
        foreach ($instance in $instances.PSObject.Properties | Where-Object { $_.Name -notlike 'PS*' }) {
            $setup = Get-ItemProperty -Path "$sqlRoot\$($instance.Value)\Setup" -ErrorAction SilentlyContinue
            if ($setup) { "SQL Server $($setup.PatchLevel) $($setup.Edition)" }
        }
    }

    foreach ($file in Get-Item -Path "$env:ProgramFiles\PowerShell\*\pwsh.exe" -ErrorAction SilentlyContinue) {
        "PowerShell $(($file.VersionInfo.ProductVersion -split '[ +]')[0])"
    }

    foreach ($folder in Get-ChildItem -Path "$env:ProgramFiles\dotnet\shared\Microsoft.NETCore.App" -Directory -ErrorAction SilentlyContinue) {
        ".NET $($folder.Name)"
    }

    $uninstallKeys = @(
        'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*'
        'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*'
    )
    $serverProducts = '^Microsoft (Exchange Server (2016|2019|Subscription)|SharePoint Server (2016|2019|Subscription)|Office LTSC|System Center \d{4})'
    Get-ItemProperty -Path $uninstallKeys -ErrorAction SilentlyContinue | ForEach-Object {
        if ($_.DisplayName -match '^Microsoft (Entra|Azure AD) Connect( Sync)?$') { "Entra Connect Sync $($_.DisplayVersion)" }
        elseif ($_.DisplayName -match $serverProducts) { $_.DisplayName }
    } | Select-Object -Unique
}

function Get-DirectoryServer {
    # Plain LDAP, so the ActiveDirectory module is not needed. It skips disabled accounts and clusters' virtual names.
    param([string]$SearchBase, [int]$ActiveDays)

    $root = [adsi]$SearchBase
    $since = (Get-Date).AddDays(-$ActiveDays).ToFileTimeUtc()
    $filter = "(&(objectCategory=computer)(operatingSystem=*Server*)(!(userAccountControl:1.2.840.113556.1.4.803:=2))(!(servicePrincipalName=MSClusterVirtualServer/*))(lastLogonTimestamp>=$since))"

    $searcher = [System.DirectoryServices.DirectorySearcher]::new($root, $filter)
    $searcher.PageSize = 500
    $searcher.PropertiesToLoad.AddRange([string[]]('dNSHostName', 'name'))

    $searcher.FindAll() | ForEach-Object {
        $dnsName = $_.Properties['dnshostname']
        if ($dnsName.Count) { [string]$dnsName[0] } else { [string]$_.Properties['name'][0] }
    } | Sort-Object -Unique
}

if ($FromActiveDirectory) {
    $ComputerName = @(Get-DirectoryServer -SearchBase $SearchBase -ActiveDays $ActiveDays)
    if (-not $ComputerName) { throw 'No servers found in Active Directory / No hay servidores en Active Directory' }
    Write-Warning "$($ComputerName.Count) servers in Active Directory / servidores en Active Directory"
}

if ($ComputerName) {
    $found = Invoke-Command -ComputerName $ComputerName -ScriptBlock $readVersions -ErrorAction SilentlyContinue |
        ForEach-Object { [pscustomobject]@{ Name = $_.PSComputerName; Line = [string]$_ } }

    $answered = @($found | ForEach-Object { $_.Name })
    $silent = @($ComputerName | Where-Object { $_ -notin $answered })
    if ($silent.Count) { Write-Warning "$($silent.Count) not read / sin leer. They are missing from the list / faltan en la lista." }
}
else {
    $found = & $readVersions | ForEach-Object { [pscustomobject]@{ Name = $env:COMPUTERNAME; Line = [string]$_ } }
}

if ($WithNames) {
    $found | ForEach-Object { "$($_.Name), $($_.Line)" }
}
else {
    $found | Group-Object -Property Line | Sort-Object -Property Name | ForEach-Object { "$($_.Count) x $($_.Name)" }
}
