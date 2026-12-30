# Consola Abierta - https://consolaabierta.com
# Read-only. The data is downloaded from the site; nothing about your servers is sent.
# Solo lectura. Los datos se descargan de la web; no se envia nada de tus servidores.
$script:Site = 'https://consolaabierta.com/assets/data/'
$script:Cache = @{}

function Get-CAData {
    param([Parameter(Mandatory)][ValidateSet('support-dates', 'exposure', 'workstations')][string]$Name, [string]$Path)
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
        # Windows 11 still calls itself Windows 10 in this value.
        $product = if ([int]$version.CurrentBuild -ge 22000 -and $version.InstallationType -eq 'Client') { $version.ProductName -replace 'Windows 10', 'Windows 11' } else { $version.ProductName }
        [pscustomobject]@{ Computer = $env:COMPUTERNAME; Product = $product; Build = "$($version.CurrentBuild).$($version.UBR)" }
    }
    if ($ComputerName) { Invoke-Command -ComputerName $ComputerName -ScriptBlock $read | Select-Object Computer, Product, Build } else { & $read }
}

# What the count of fixes cannot say about a version whose support has ended. Not exported.
function Get-CASupportNote {
    param([Parameter(Mandatory)]$Version, [string]$Product, [Parameter(Mandatory)][string]$Today)
    $ends = $Version.ends
    if ($Product -match 'LTS[BC]') { $end = $ends.ltsc }
    elseif (-not $ends.enterprise) { return 'Only the LTSC edition of this version still gets updates.' }
    elseif (-not $Product) { $end = $ends.enterprise }
    else { $end = if ($Product -match 'Enterprise|Education' -and $Product -notmatch 'Pro Education') { $ends.enterprise } else { $ends.pro } }
    if (-not $end -or $end -ge $Today) { return '' }
    $last = @($Version.releases | Where-Object { $_[3] -gt 0 })[-1][1]
    if ($Version.name -like 'Windows 10*' -and $last -gt $end) { return "Support ended on $end. Later updates need Extended Security Updates." }
    "No more updates for this edition since $end. Move to a newer version."
}

function Test-CAPatchLevel {
    <#
    .SYNOPSIS
    Security fixes a Windows Server, Windows 11 or Windows 10 build is missing. / Correcciones de seguridad que le faltan a una compilacion.
    .DESCRIPTION
    Counts the fixes published after that build, the ones for flaws on CISA's exploited list, and the update to install.
    Covers Windows Server 2016 to 2025, Windows 11 23H2 and later, Windows 10 22H2 and Windows 10 LTSC 2021.
    Use -DataPath with a folder that holds exposure.json and workstations.json to work without internet.
    Windows 11 24H2 and Windows Server 2025 share build 26100: with -Build alone it is taken for the server. Add -Product 'Windows 11 Pro'.
    Note says what the number does not: a version that no longer gets updates, or that needs Extended Security Updates.
    .EXAMPLE
    Test-CAPatchLevel
    .EXAMPLE
    Get-CABuild -ComputerName SRV1, SRV2 | Test-CAPatchLevel
    .EXAMPLE
    Test-CAPatchLevel -Build 20348.5761
    .EXAMPLE
    Test-CAPatchLevel -Build 26100.7623 -Product 'Windows 11 Pro'
    #>
    [CmdletBinding()]
    param([Parameter(ValueFromPipelineByPropertyName, ValueFromPipeline)][string]$Build, [Parameter(ValueFromPipelineByPropertyName)][string]$Computer, [Parameter(ValueFromPipelineByPropertyName)][string]$Product, [string]$DataPath)
    process {
        if (-not $Build) { $local = Get-CABuild; $Build = $local.Build; $Computer = $local.Computer; $Product = $local.Product }
        if ($Build -notmatch '^(?:10\.0\.)?(\d{5})\.(\d+)$') { Write-Error "Not a full build number: '$Build'. Example: 20348.5761"; return }
        $base, $revision = [int]$Matches[1], [int]$Matches[2]
        $names = @{ ws2016 = 'Windows Server 2016'; ws2019 = 'Windows Server 2019'; ws2022 = 'Windows Server 2022'; ws2025 = 'Windows Server 2025' }
        # The name decides: Windows 10 and 11 share some build numbers with Windows Server.
        $isServer = if ($Product) { $Product -match 'Server' } else { $base -in 14393, 17763, 20348, 26100 }
        $note = ''
        if ($isServer) {
            $data = Get-CAData -Name exposure -Path $DataPath
            $found = $data.servers.PSObject.Properties | Where-Object { $_.Value.build -eq $base }
            if (-not $found) { Write-Error "Build $base is not covered: only Windows Server 2016, 2019, 2022 and 2025."; return }
            $server, $title = $found.Value, $names[$found.Name]
        } else {
            $data = Get-CAData -Name workstations -Path $DataPath
            $server = $data.workstations."$base"
            if (-not $server) { Write-Error "Build $base is not covered: only Windows 11 23H2 and later, Windows 10 22H2 and Windows 10 LTSC 2021."; return }
            $title = $server.name
            $note = Get-CASupportNote -Version $server -Product $Product -Today $data.version
        }
        # A hotpatch has a lower number and the same fixes as that month's full update.
        $hot = $server.hotpatch | Where-Object { $_[0] -eq $revision } | Select-Object -First 1
        if ($hot) { $revision = $hot[1] }
        $missing = @($server.releases | Where-Object { $_[0] -gt $revision -and $_[3] -gt 0 })
        $latest = @($server.releases | Where-Object { $_[3] -gt 0 })[-1]
        $exploited = @($server.exploited | Where-Object { $_[1] -gt $revision } | ForEach-Object { $_[0] })
        $fixes = ($missing | ForEach-Object { $_[3] } | Measure-Object -Sum).Sum
        [pscustomobject]@{
            Computer = $Computer; Product = $title; Build = $Build; UpToDate = $missing.Count -eq 0 -and $note -notlike 'No more updates*'; MissingUpdates = $missing.Count; MissingFixes = [int]$fixes
            ExploitedCount = $exploited.Count; Exploited = $exploited; Install = $latest[2]; TargetBuild = "$base.$($latest[0])"; DataDate = $data.version; Note = $note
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
