# Consola Abierta - https://consolaabierta.com
# Read-only. The data is downloaded from the site; nothing about your servers is sent.
# Solo lectura. Los datos se descargan de la web; no se envia nada de tus servidores.
$script:Site = 'https://consolaabierta.com/assets/data/'
$script:Cache = @{}

# Private functions

function Get-CAData {
    param(
        [Parameter(Mandatory)]
        [ValidateSet('support-dates', 'exposure', 'workstations')]
        [string]$Name,

        [string]$Path
    )

    if ($Path) {
        $file = Join-Path -Path $Path -ChildPath "$Name.json"
        return Get-Content -LiteralPath $file -Raw -Encoding UTF8 | ConvertFrom-Json
    }
    if (-not $script:Cache[$Name]) {
        # Windows PowerShell 5.1 does not always offer TLS 1.2.
        [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
        $script:Cache[$Name] = Invoke-RestMethod -Uri "$script:Site$Name.json" -UseBasicParsing
    }
    $script:Cache[$Name]
}

function ConvertFrom-CARelease {
    # The published file stores each release as an array to stay small: revision, date, KB, fixes.
    param([Parameter(ValueFromPipeline)]$Release)

    process {
        [pscustomobject]@{
            Revision = [int]$Release[0]
            Date     = $Release[1]
            KB       = $Release[2]
            Fixes    = [int]$Release[3]
        }
    }
}

function Get-CASupportNote {
    # What the number of fixes cannot say about a version whose support has ended.
    param(
        [Parameter(Mandatory)]$Version,
        [string]$Product,
        [Parameter(Mandatory)][string]$Today,
        [string]$LastSecurityUpdate
    )

    $ends = $Version.ends
    $isLtsc = $Product -match 'LTS[BC]'
    if (-not $isLtsc -and -not $ends.enterprise) { return 'Only the LTSC edition of this version still gets updates.' }

    $isEnterprise = -not $Product -or ($Product -match 'Enterprise|Education' -and $Product -notmatch 'Pro Education')
    $end = if ($isLtsc) { $ends.ltsc } elseif ($isEnterprise) { $ends.enterprise } else { $ends.pro }

    if (-not $end -or $end -ge $Today) { return '' }
    if ($Version.name -like 'Windows 10*' -and $LastSecurityUpdate -gt $end) {
        return "Support ended on $end. Later updates need Extended Security Updates."
    }
    "No more updates for this edition since $end. Move to a newer version."
}

# Public functions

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

    $readBuild = {
        $version = Get-ItemProperty -Path 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion'
        $product = $version.ProductName
        # Windows 11 still calls itself Windows 10 in this value.
        if ($version.InstallationType -eq 'Client' -and [int]$version.CurrentBuild -ge 22000) {
            $product = $product -replace 'Windows 10', 'Windows 11'
        }
        [pscustomobject]@{
            Computer = $env:COMPUTERNAME
            Product  = $product
            Build    = "$($version.CurrentBuild).$($version.UBR)"
        }
    }

    if ($ComputerName) {
        Invoke-Command -ComputerName $ComputerName -ScriptBlock $readBuild | Select-Object -Property Computer, Product, Build
    }
    else {
        & $readBuild
    }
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
    param(
        [Parameter(ValueFromPipeline, ValueFromPipelineByPropertyName)]
        [string]$Build,

        [Parameter(ValueFromPipelineByPropertyName)]
        [string]$Computer,

        [Parameter(ValueFromPipelineByPropertyName)]
        [string]$Product,

        [string]$DataPath
    )

    begin {
        $serverNames = @{
            14393 = 'Windows Server 2016'
            17763 = 'Windows Server 2019'
            20348 = 'Windows Server 2022'
            26100 = 'Windows Server 2025'
        }
    }

    process {
        if (-not $Build) {
            $thisComputer = Get-CABuild
            $Build = $thisComputer.Build
            $Computer = $thisComputer.Computer
            $Product = $thisComputer.Product
        }
        if ($Build -notmatch '^(?:10\.0\.)?(?<base>\d{5})\.(?<revision>\d+)$') {
            Write-Error "Not a full build number: '$Build'. Example: 20348.5761"
            return
        }
        $base = [int]$Matches.base
        $revision = [int]$Matches.revision

        # The name decides: Windows 10 and 11 share some build numbers with Windows Server.
        $isServer = if ($Product) { $Product -match 'Server' } else { $serverNames.ContainsKey($base) }
        if ($isServer) {
            $data = Get-CAData -Name exposure -Path $DataPath
            $version = $data.servers.PSObject.Properties.Value | Where-Object build -EQ $base
            $title = $serverNames[$base]
            $covered = 'Windows Server 2016, 2019, 2022 and 2025'
        }
        else {
            $data = Get-CAData -Name workstations -Path $DataPath
            $version = $data.workstations."$base"
            $title = $version.name
            $covered = 'Windows 11 23H2 and later, Windows 10 22H2 and Windows 10 LTSC 2021'
        }
        if (-not $version) {
            Write-Error "Build $base is not covered: only $covered."
            return
        }

        # A hotpatch has a lower number and the same fixes as that month's full update.
        $hotpatch = $version.hotpatch | Where-Object { $_[0] -eq $revision } | Select-Object -First 1
        if ($hotpatch) { $revision = $hotpatch[1] }

        $securityUpdates = @($version.releases | ConvertFrom-CARelease | Where-Object Fixes -GT 0)
        $latest = $securityUpdates[-1]
        $missing = @($securityUpdates | Where-Object Revision -GT $revision)
        $exploited = @($version.exploited | Where-Object { $_[1] -gt $revision } | ForEach-Object { $_[0] })

        $note = ''
        if (-not $isServer) {
            $note = Get-CASupportNote -Version $version -Product $Product -Today $data.version -LastSecurityUpdate $latest.Date
        }

        [pscustomobject]@{
            Computer       = $Computer
            Product        = $title
            Build          = $Build
            UpToDate       = $missing.Count -eq 0 -and $note -notlike 'No more updates*'
            MissingUpdates = $missing.Count
            MissingFixes   = [int]($missing | Measure-Object -Property Fixes -Sum).Sum
            ExploitedCount = $exploited.Count
            Exploited      = $exploited
            Install        = $latest.KB
            TargetBuild    = "$base.$($latest.Revision)"
            DataDate       = $data.version
            Note           = $note
        }
    }
}

function Get-CASupportDate {
    <#
    .SYNOPSIS
    End of support of Microsoft products. / Fin de soporte de productos de Microsoft.
    .EXAMPLE
    Get-CASupportDate 'SQL Server*'
    .EXAMPLE
    Get-CASupportDate | Where-Object DaysLeft -lt 365
    #>
    [CmdletBinding()]
    param(
        [Parameter(Position = 0)]
        [string]$Name = '*',

        [string]$DataPath
    )

    $today = (Get-Date).Date
    $data = Get-CAData -Name support-dates -Path $DataPath

    foreach ($group in 'windowsServer', 'sqlServer', 'powershell', 'dotnet', 'windowsClient', 'products') {
        foreach ($product in $data.$group | Where-Object name -Like $Name) {
            $end = $null
            $daysLeft = $null
            if ($product.end) {
                $end = [datetime]::ParseExact($product.end, 'yyyy-MM-dd', [cultureinfo]::InvariantCulture)
                $daysLeft = ($end - $today).Days
            }
            [pscustomobject]@{
                Product      = $product.name
                EndOfSupport = $end
                DaysLeft     = $daysLeft
                Supported    = -not $end -or $end -ge $today
                Source       = $product.source
            }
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
    param(
        [ValidateSet('en', 'es')]
        [string]$Language = 'en',

        [switch]$IncludePast,

        [string]$DataPath
    )

    $today = Get-Date -Format 'yyyy-MM-dd'
    $data = Get-CAData -Name support-dates -Path $DataPath

    foreach ($deadline in $data.events) {
        # A date without a day ("2027-05") counts until the month ends.
        $lastDay = if ($deadline.date.Length -eq 7) { "$($deadline.date)-31" } else { $deadline.date }
        if (-not $IncludePast -and $lastDay -lt $today) { continue }

        [pscustomobject]@{
            Date  = $deadline.date
            What  = $deadline.$Language
            Guide = $deadline.guide.$Language
        }
    }
}

Export-ModuleMember -Function Get-CABuild, Test-CAPatchLevel, Get-CASupportDate, Get-CADeadline
