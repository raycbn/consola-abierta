<#
.SYNOPSIS
  Tells whether this Windows Server already uses the 2023 Secure Boot certificates and, if not, what is missing.
.DESCRIPTION
  Read-only: changes nothing and sends nothing. Run it in Windows PowerShell 5.1 as administrator.
  It reads the certificates stored in the firmware (KEK and DB), not only the registry status.
  Sources: https://support.microsoft.com/en-us/servicing/os/secure-boot/2026/03/secure-boot-troubleshooting-guide
  Consola Abierta - https://consolaabierta.com
.EXAMPLE
  .\Get-SecureBootCertStatus.ps1
.EXAMPLE
  Invoke-Command -ComputerName (Get-Content .\servers.txt) -FilePath .\Get-SecureBootCertStatus.ps1 |
    Export-Csv .\secure-boot.csv -NoTypeInformation -Encoding UTF8
#>
[CmdletBinding()]
param()

function Get-FirmwareCertificate {
    # Names of the X.509 certificates in a firmware variable. Layout: EFI_SIGNATURE_LIST in the UEFI specification.
    param([Parameter(Mandatory)][string]$Variable)

    $x509Type = [guid]'a5c059a1-94e4-4aa7-87b5-ab155c2bf072'
    $listHeaderSize = 28
    $ownerSize = 16

    [byte[]]$bytes = (Get-SecureBootUEFI -Name $Variable -ErrorAction Stop).Bytes
    $listStart = 0
    while ($listStart + $listHeaderSize -le $bytes.Length) {
        $type = [guid][byte[]]$bytes[$listStart..($listStart + 15)]
        $listSize = [BitConverter]::ToUInt32($bytes, $listStart + 16)
        $extraHeaderSize = [BitConverter]::ToUInt32($bytes, $listStart + 20)
        $itemSize = [BitConverter]::ToUInt32($bytes, $listStart + 24)
        $listEnd = $listStart + $listSize

        if ($listSize -lt $listHeaderSize -or $itemSize -le $ownerSize -or $listEnd -gt $bytes.Length) {
            throw "Unexpected data in $Variable"
        }
        if ($type -eq $x509Type) {
            for ($item = $listStart + $listHeaderSize + $extraHeaderSize; $item + $itemSize -le $listEnd; $item += $itemSize) {
                [byte[]]$content = $bytes[($item + $ownerSize)..($item + $itemSize - 1)]
                $certificate = [Security.Cryptography.X509Certificates.X509Certificate2]::new($content)
                $certificate.GetNameInfo('SimpleName', $false)
            }
        }
        $listStart = $listEnd
    }
}

function Get-MissingCertificate {
    param([string[]]$Kek, [string[]]$Db)

    if ($Db -notcontains 'Windows UEFI CA 2023') { 'DB: Windows UEFI CA 2023' }
    if ($Kek -notcontains 'Microsoft Corporation KEK 2K CA 2023') { 'KEK: Microsoft Corporation KEK 2K CA 2023' }

    # Only needed when the firmware already trusted the 2011 third-party certificate.
    if ($Db -contains 'Microsoft Corporation UEFI CA 2011') {
        'Microsoft UEFI CA 2023', 'Microsoft Option ROM UEFI CA 2023' |
            Where-Object { $Db -notcontains $_ } |
            ForEach-Object { "DB: $_" }
    }
}

$registryKey = 'HKLM:\SYSTEM\CurrentControlSet\Control\SecureBoot'
$settings = Get-ItemProperty -Path $registryKey -ErrorAction SilentlyContinue
$servicing = Get-ItemProperty -Path "$registryKey\Servicing" -ErrorAction SilentlyContinue
$system = Get-CimInstance -ClassName Win32_OperatingSystem

# Firmware
$problem = ''
try {
    $secureBoot = if (Confirm-SecureBootUEFI -ErrorAction Stop) { 'On' } else { 'Off' }
}
catch [System.PlatformNotSupportedException] {
    $secureBoot = 'Not supported'
}
catch {
    $secureBoot = 'Unknown'
    $problem = $_.Exception.Message
}

$missing = @()
$firmwareRead = $false
if ($secureBoot -in 'On', 'Off') {
    try {
        $missing = @(Get-MissingCertificate -Kek (Get-FirmwareCertificate KEK) -Db (Get-FirmwareCertificate db))
        $firmwareRead = $true
    }
    catch {
        $problem = $_.Exception.Message
    }
}

# What Windows says about its own update
$status = "$($servicing.UEFICA2023Status)"
$errorCode = [uint32]0
if ($null -ne $servicing.UEFICA2023Error) {
    # The registry returns a signed number.
    $errorCode = [uint32]([int64]$servicing.UEFICA2023Error -band 4294967295)
}
$errorText = ''
if ($errorCode) {
    $errorText = '0x{0:X8}' -f $errorCode
    $isWin32Error = ($errorCode -shr 16) -eq 0x8007
    if ($isWin32Error) { $errorText += ' ' + [ComponentModel.Win32Exception]::new([int]($errorCode -band 0xFFFF)).Message }
}

$verdict = switch ($true) {
    ($secureBoot -eq 'Not supported') { 'Not applicable: BIOS boot'; break }
    ($secureBoot -eq 'Off') { 'Not applicable: Secure Boot is off'; break }
    ($secureBoot -eq 'Unknown' -or -not $firmwareRead) { 'Unknown: run as administrator'; break }
    ($missing.Count -eq 0 -and $status -eq 'Updated') { 'Done'; break }
    ($missing.Count -eq 0 -and -not $status) { 'Check: certificates present, no status from Windows'; break }
    ($errorCode -ne 0) { 'Blocked: see Error and LastEvent'; break }
    ($missing.Count -eq 0) { 'Almost: certificates present, boot manager pending'; break }
    ($status -eq 'InProgress') { 'In progress'; break }
    default { 'Pending' }
}

$task = Get-ScheduledTask -TaskPath '\Microsoft\Windows\PI\' -TaskName 'Secure-Boot-Update' -ErrorAction SilentlyContinue
$eventFilter = @{
    LogName      = 'System'
    ProviderName = 'Microsoft-Windows-TPM-WMI'
    Id           = 1032, 1795, 1796, 1797, 1799, 1800, 1801, 1802, 1803, 1808
}
$lastEvent = Get-WinEvent -FilterHashtable $eventFilter -MaxEvents 1 -ErrorAction SilentlyContinue

[pscustomobject]@{
    Computer         = $env:COMPUTERNAME
    System           = $system.Caption -replace '^Microsoft '
    Verdict          = $verdict
    SecureBoot       = $secureBoot
    Missing          = $missing -join '; '
    Status           = if ($status) { $status } else { 'Not present' }
    BootManager2023  = $servicing.WindowsUEFICA2023Capable -eq 2
    Error            = $errorText
    AvailableUpdates = if ($null -ne $settings.AvailableUpdates) { '0x{0:X4}' -f $settings.AvailableUpdates } else { 'Not present' }
    Task             = if ($task) { "$($task.State)" } else { 'Not found' }
    LastEvent        = if ($lastEvent) { '{0} ({1:yyyy-MM-dd HH:mm})' -f $lastEvent.Id, $lastEvent.TimeCreated } else { '' }
    Problem          = $problem
}
