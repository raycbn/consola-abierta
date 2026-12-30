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

# Names of the X.509 certificates in a firmware variable. Layout: EFI_SIGNATURE_LIST in the UEFI specification.
function Get-FirmwareCertificate([string]$Variable) {
    $x509 = [guid]'a5c059a1-94e4-4aa7-87b5-ab155c2bf072'
    [byte[]]$bytes = (Get-SecureBootUEFI -Name $Variable -ErrorAction Stop).Bytes
    $at = 0
    while ($at + 28 -le $bytes.Length) {
        $type = [guid][byte[]]$bytes[$at..($at + 15)]
        $listSize = [BitConverter]::ToUInt32($bytes, $at + 16)
        $headerSize = [BitConverter]::ToUInt32($bytes, $at + 20)
        $itemSize = [BitConverter]::ToUInt32($bytes, $at + 24)
        if ($listSize -lt 28 -or $itemSize -le 16 -or $at + $listSize -gt $bytes.Length) { throw "Unexpected data in $Variable" }
        if ($type -eq $x509) {
            for ($i = $at + 28 + $headerSize; $i + $itemSize -le $at + $listSize; $i += $itemSize) {
                $cert = [Security.Cryptography.X509Certificates.X509Certificate2]::new([byte[]]$bytes[($i + 16)..($i + $itemSize - 1)])
                $cert.GetNameInfo('SimpleName', $false)
            }
        }
        $at += $listSize
    }
}

$key = 'HKLM:\SYSTEM\CurrentControlSet\Control\SecureBoot'
$main = Get-ItemProperty $key -ErrorAction SilentlyContinue
$svc = Get-ItemProperty "$key\Servicing" -ErrorAction SilentlyContinue
$os = Get-CimInstance Win32_OperatingSystem

$problem = ''
try { $secureBoot = if (Confirm-SecureBootUEFI -ErrorAction Stop) { 'On' } else { 'Off' } }
catch [System.PlatformNotSupportedException] { $secureBoot = 'Not supported' }
catch { $secureBoot = 'Unknown'; $problem = $_.Exception.Message }

$kek = @(); $db = @(); $firmwareRead = $false
if ($secureBoot -in 'On', 'Off') {
    try { $kek = @(Get-FirmwareCertificate KEK); $db = @(Get-FirmwareCertificate db); $firmwareRead = $true }
    catch { $problem = $_.Exception.Message }
}

$missing = [Collections.Generic.List[string]]::new()
if ($firmwareRead) {
    if ($db -notcontains 'Windows UEFI CA 2023') { $missing.Add('DB: Windows UEFI CA 2023') }
    if ($kek -notcontains 'Microsoft Corporation KEK 2K CA 2023') { $missing.Add('KEK: Microsoft Corporation KEK 2K CA 2023') }
    # Only needed when the firmware already trusted the 2011 third-party certificate.
    if ($db -contains 'Microsoft Corporation UEFI CA 2011') {
        foreach ($name in 'Microsoft UEFI CA 2023', 'Microsoft Option ROM UEFI CA 2023') { if ($db -notcontains $name) { $missing.Add("DB: $name") } }
    }
}

$code = [uint32]0
if ($null -ne $svc.UEFICA2023Error) { $code = [uint32]([int64]$svc.UEFICA2023Error -band 4294967295) }
$errorText = ''
if ($code) {
    $errorText = '0x{0:X8}' -f $code
    if (($code -shr 16) -eq 0x8007) { $errorText += ' ' + [ComponentModel.Win32Exception]::new([int]($code -band 0xFFFF)).Message }
}

$status = "$($svc.UEFICA2023Status)"
$bootManager2023 = $svc.WindowsUEFICA2023Capable -eq 2
$verdict = switch ($true) {
    ($secureBoot -eq 'Not supported') { 'Not applicable: BIOS boot'; break }
    ($secureBoot -eq 'Off') { 'Not applicable: Secure Boot is off'; break }
    ($secureBoot -eq 'Unknown' -or -not $firmwareRead) { 'Unknown: run as administrator'; break }
    ($missing.Count -eq 0 -and $status -eq 'Updated') { 'Done'; break }
    ($missing.Count -eq 0 -and -not $status) { 'Check: certificates present, no status from Windows'; break }
    ($code -ne 0) { 'Blocked: see Error and LastEvent'; break }
    ($missing.Count -eq 0) { 'Almost: certificates present, boot manager pending'; break }
    ($status -eq 'InProgress') { 'In progress'; break }
    default { 'Pending' }
}

$task = Get-ScheduledTask -TaskPath '\Microsoft\Windows\PI\' -TaskName 'Secure-Boot-Update' -ErrorAction SilentlyContinue
$last = Get-WinEvent -FilterHashtable @{ LogName = 'System'; ProviderName = 'Microsoft-Windows-TPM-WMI'; Id = 1032, 1795, 1796, 1797, 1799, 1800, 1801, 1802, 1803, 1808 } -MaxEvents 1 -ErrorAction SilentlyContinue

[pscustomobject]@{
    Computer         = $env:COMPUTERNAME
    System           = $os.Caption -replace '^Microsoft '
    Verdict          = $verdict
    SecureBoot       = $secureBoot
    Missing          = $missing -join '; '
    Status           = if ($status) { $status } else { 'Not present' }
    BootManager2023  = $bootManager2023
    Error            = $errorText
    AvailableUpdates = if ($null -ne $main.AvailableUpdates) { '0x{0:X4}' -f $main.AvailableUpdates } else { 'Not present' }
    Task             = if ($task) { "$($task.State)" } else { 'Not found' }
    LastEvent        = if ($last) { '{0} ({1:yyyy-MM-dd HH:mm})' -f $last.Id, $last.TimeCreated } else { '' }
    Problem          = $problem
}
