# Consola Abierta - https://consolaabierta.com
# Read-only. The data is downloaded from the site; nothing about your servers is sent.
# Solo lectura. Los datos se descargan de la web; no se envia nada de tus servidores.
$script:Site = 'https://consolaabierta.com/assets/data/'
$script:Cache = @{}

function Get-CAData {
    param([Parameter(Mandatory)][ValidateSet('support-dates', 'exposure')][string]$Name, [string]$Path)
    if ($Path) { return Get-Content -LiteralPath (Join-Path $Path "$Name.json") -Raw -Encoding UTF8 | ConvertFrom-Json }
    if (-not $script:Cache[$Name]) {
        [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
        $script:Cache[$Name] = Invoke-RestMethod -Uri "$script:Site$Name.json" -UseBasicParsing
    }
    $script:Cache[$Name]
}

function Get-CABuild {
    <#
    .SYNOPSIS
    Full Windows build of this computer or of remote ones. / Compilacion completa de este equipo o de otros.
    .EXAMPLE
    Get-CABuild
    .EXAMPLE
    Get-CABuild -ComputerName SRV1, SRV2
    #>
    [CmdletBinding()]
    param([string[]]$ComputerName)
    $read = {
        $version = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion'
        [pscustomobject]@{ Computer = $env:COMPUTERNAME; Product = $version.ProductName; Build = "$($version.CurrentBuild).$($version.UBR)" }
    }
    if ($ComputerName) { Invoke-Command -ComputerName $ComputerName -ScriptBlock $read | Select-Object Computer, Product, Build } else { & $read }
}

function Test-CAPatchLevel {
    <#
    .SYNOPSIS
    Security fixes a Windows Server build is missing. / Correcciones de seguridad que le faltan a una compilacion.
    .DESCRIPTION
    Counts the fixes published after that build, the ones for flaws on CISA's exploited list, and the update to install.
    Covers Windows Server 2016 to 2025. Use -DataPath with a folder that holds exposure.json to work without internet.
    .EXAMPLE
    Test-CAPatchLevel
    .EXAMPLE
    Get-CABuild -ComputerName SRV1, SRV2 | Test-CAPatchLevel
    .EXAMPLE
    Test-CAPatchLevel -Build 20348.5761
    #>
    [CmdletBinding()]
    param([Parameter(ValueFromPipelineByPropertyName, ValueFromPipeline)][string]$Build, [Parameter(ValueFromPipelineByPropertyName)][string]$Computer, [Parameter(ValueFromPipelineByPropertyName)][string]$Product, [string]$DataPath)
    process {
        if (-not $Build) { $local = Get-CABuild; $Build = $local.Build; $Computer = $local.Computer; $Product = $local.Product }
        # Windows 10 and 11 share some build numbers with Windows Server.
        if ($Product -and $Product -notmatch 'Server') { Write-Error "$Computer runs $Product. Only Windows Server is covered."; return }
        if ($Build -notmatch '^(?:10\.0\.)?(\d{5})\.(\d+)$') { Write-Error "Not a full build number: '$Build'. Example: 20348.5761"; return }
        $base, $revision = [int]$Matches[1], [int]$Matches[2]
        $data = Get-CAData -Name exposure -Path $DataPath
        $names = @{ ws2016 = 'Windows Server 2016'; ws2019 = 'Windows Server 2019'; ws2022 = 'Windows Server 2022'; ws2025 = 'Windows Server 2025' }
        $found = $data.servers.PSObject.Properties | Where-Object { $_.Value.build -eq $base }
        if (-not $found) { Write-Error "Build $base is not covered: only Windows Server 2016, 2019, 2022 and 2025."; return }
        $server = $found.Value
        # A hotpatch has a lower number and the same fixes as that month's full update.
        $hot = $server.hotpatch | Where-Object { $_[0] -eq $revision } | Select-Object -First 1
        if ($hot) { $revision = $hot[1] }
        $missing = @($server.releases | Where-Object { $_[0] -gt $revision -and $_[3] -gt 0 })
        $latest = @($server.releases | Where-Object { $_[3] -gt 0 })[-1]
        $exploited = @($server.exploited | Where-Object { $_[1] -gt $revision } | ForEach-Object { $_[0] })
        $fixes = ($missing | ForEach-Object { $_[3] } | Measure-Object -Sum).Sum
        [pscustomobject]@{
            Computer = $Computer; Product = $names[$found.Name]; Build = $Build; UpToDate = $missing.Count -eq 0; MissingUpdates = $missing.Count; MissingFixes = [int]$fixes
            ExploitedCount = $exploited.Count; Exploited = $exploited; Install = $latest[2]; TargetBuild = "$base.$($latest[0])"; DataDate = $data.version
        }
    }
}

function Get-CASupportDate {
    <#
    .SYNOPSIS
    End of support of Microsoft server products. / Fin de soporte de productos de Microsoft.
    .EXAMPLE
    Get-CASupportDate 'SQL Server*'
    .EXAMPLE
    Get-CASupportDate | Where-Object DaysLeft -lt 365
    #>
    [CmdletBinding()]
    param([Parameter(Position = 0)][string]$Name = '*', [string]$DataPath)
    $data = Get-CAData -Name support-dates -Path $DataPath
    foreach ($group in 'windowsServer', 'sqlServer', 'powershell', 'dotnet', 'windowsClient', 'products') {
        foreach ($item in $data.$group | Where-Object name -Like $Name) {
            $end = if ($item.end) { [datetime]::ParseExact($item.end, 'yyyy-MM-dd', [cultureinfo]::InvariantCulture) }
            [pscustomobject]@{ Product = $item.name; EndOfSupport = $end; DaysLeft = if ($end) { ($end - (Get-Date).Date).Days }; Supported = -not $end -or $end -ge (Get-Date).Date; Source = $item.source }
        }
    }
}

function Get-CADeadline {
    <#
    .SYNOPSIS
    Dates on which something stops working on Microsoft servers. / Fechas en las que algo deja de funcionar.
    .EXAMPLE
    Get-CADeadline -Language es
    #>
    [CmdletBinding()]
    param([ValidateSet('en', 'es')][string]$Language = 'en', [switch]$IncludePast, [string]$DataPath)
    $today = (Get-Date).ToString('yyyy-MM-dd')
    (Get-CAData -Name support-dates -Path $DataPath).events |
        # A date without a day ("2027-05") counts until the month ends.
        Where-Object { $IncludePast -or $(if ($_.date.Length -eq 7) { "$($_.date)-31" } else { $_.date }) -ge $today } |
        ForEach-Object { [pscustomobject]@{ Date = $_.date; What = $_.$Language; Guide = $_.guide.$Language } }
}

Export-ModuleMember -Function Get-CABuild, Test-CAPatchLevel, Get-CASupportDate, Get-CADeadline
