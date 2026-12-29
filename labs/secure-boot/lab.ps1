$ErrorActionPreference = 'Stop'
$s = "$PSScriptRoot\..\..\assets\resources\Get-SecureBootCertStatus.ps1"
$key = 'HKLM:\SYSTEM\CurrentControlSet\Control\SecureBoot'
$cv = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion'
$script:bad = 0
function Check($name, $ok) { if ($ok) { "PASS $name" } else { "FAIL $name"; $script:bad = 1 } }
"OS: $((Get-CimInstance Win32_OperatingSystem).Caption) $($cv.CurrentBuild).$($cv.UBR)  PS $($PSVersionTable.PSVersion)"

'--- 1. this machine, untouched'
$before = (reg query 'HKLM\SYSTEM\CurrentControlSet\Control\SecureBoot' /s) -join "`n"
$r = & $s
$r | Format-List | Out-String -Width 200
Check 'registry unchanged' (((reg query 'HKLM\SYSTEM\CurrentControlSet\Control\SecureBoot' /s) -join "`n") -eq $before)
$before
"Confirm-SecureBootUEFI: $(try { Confirm-SecureBootUEFI } catch { $_.Exception.GetType().FullName + ' ' + $_.Exception.Message })"
foreach ($v in 'PK', 'KEK', 'db') { try { "$v bytes: $((Get-SecureBootUEFI $v).Bytes.Length)" } catch { "$v $($_.Exception.Message)" } }
foreach ($v in 'KEK', 'db') {
    $text = [Text.Encoding]::ASCII.GetString((Get-SecureBootUEFI $v).Bytes)
    foreach ($n in 'Microsoft Corporation KEK CA 2011', 'Microsoft Corporation KEK 2K CA 2023', 'Microsoft Windows Production PCA 2011', 'Microsoft Corporation UEFI CA 2011', 'Windows UEFI CA 2023', 'Microsoft UEFI CA 2023', 'Microsoft Option ROM UEFI CA 2023') {
        if ($text.Contains($n)) { "  $v contains $n" }
    }
}
'Events:'
Get-WinEvent -FilterHashtable @{ LogName = 'System'; ProviderName = 'Microsoft-Windows-TPM-WMI' } -MaxEvents 15 -ErrorAction SilentlyContinue |
    ForEach-Object { '{0:u} {1} {2}' -f $_.TimeCreated, $_.Id, ($_.Message -split "`n")[0] }
'Error 4425 means: ' + (New-Object ComponentModel.Win32Exception 4425).Message

'--- 1b. through remoting, as in the example'
Enable-PSRemoting -Force -SkipNetworkProfileCheck | Out-Null
$remote = Invoke-Command -ComputerName localhost -FilePath $s
$remote | Export-Csv "$env:TEMP\sb.csv" -NoTypeInformation -Encoding UTF8
Check "remote run gives the same verdict: $($remote.Verdict)" ($remote.Verdict -eq $r.Verdict -and $remote.Status -eq $r.Status -and @(Import-Csv "$env:TEMP\sb.csv").Count -eq 1)

'--- 2. Microsoft procedure on this machine (no restart is possible here)'
reg add HKLM\SYSTEM\CurrentControlSet\Control\SecureBoot /v AvailableUpdates /t REG_DWORD /d 0x5944 /f
Enable-ScheduledTask -TaskPath '\Microsoft\Windows\PI\' -TaskName 'Secure-Boot-Update' | Format-Table | Out-String
Start-ScheduledTask -TaskPath '\Microsoft\Windows\PI\' -TaskName 'Secure-Boot-Update'
Start-Sleep 45
& $s | Format-List | Out-String -Width 200
Get-WinEvent -FilterHashtable @{ LogName = 'System'; ProviderName = 'Microsoft-Windows-TPM-WMI' } -MaxEvents 6 -ErrorAction SilentlyContinue |
    ForEach-Object { '{0:u} {1} {2}' -f $_.TimeCreated, $_.Id, ($_.Message -split "`n")[0] }

'--- 3. simulated firmware: real parsing, invented contents'
function New-SignatureList([string[]]$Names) {
    $out = New-Object IO.MemoryStream
    foreach ($n in $Names) {
        $c = New-SelfSignedCertificate -Subject "CN=$n" -CertStoreLocation Cert:\CurrentUser\My
        $raw = $c.RawData; Remove-Item "Cert:\CurrentUser\My\$($c.Thumbprint)"
        $parts = ([guid]'a5c059a1-94e4-4aa7-87b5-ab155c2bf072').ToByteArray(), [BitConverter]::GetBytes([uint32](28 + 16 + $raw.Length)), [BitConverter]::GetBytes([uint32]0), [BitConverter]::GetBytes([uint32](16 + $raw.Length)), [guid]::NewGuid().ToByteArray(), $raw
        foreach ($p in $parts) { $out.Write($p, 0, $p.Length) }
    }
    # A SHA-256 list at the end: the parser has to skip it.
    $sha = ([guid]'c1c41626-504c-4092-aca9-41f936934328').ToByteArray() + [BitConverter]::GetBytes([uint32]76) + [BitConverter]::GetBytes([uint32]0) + [BitConverter]::GetBytes([uint32]48) + (New-Object byte[] 48)
    $out.Write($sha, 0, $sha.Length)
    , $out.ToArray()
}
function global:Confirm-SecureBootUEFI { [CmdletBinding()] param() $global:sb }
function global:Get-SecureBootUEFI { [CmdletBinding()] param($Name) [pscustomobject]@{ Bytes = $global:fw[$Name] } }
function Set-State($status, $err, $capable) {
    if (-not (Test-Path "$key\Servicing")) { New-Item "$key\Servicing" -Force | Out-Null }
    foreach ($p in 'UEFICA2023Status', 'UEFICA2023Error', 'UEFICA2023ErrorEvent', 'WindowsUEFICA2023Capable') { Remove-ItemProperty "$key\Servicing" -Name $p -ErrorAction SilentlyContinue }
    if ($status) { Set-ItemProperty "$key\Servicing" UEFICA2023Status $status }
    if ($err) { New-ItemProperty "$key\Servicing" UEFICA2023Error -PropertyType DWord -Value $err -Force | Out-Null }
    if ($capable) { New-ItemProperty "$key\Servicing" WindowsUEFICA2023Capable -PropertyType DWord -Value $capable -Force | Out-Null }
}
$oldKek = New-SignatureList 'Microsoft Corporation KEK CA 2011'
$newKek = New-SignatureList 'Microsoft Corporation KEK CA 2011', 'Microsoft Corporation KEK 2K CA 2023'
$oldDb = New-SignatureList 'Microsoft Windows Production PCA 2011', 'Microsoft Corporation UEFI CA 2011'
$winDb = New-SignatureList 'Microsoft Windows Production PCA 2011', 'Windows UEFI CA 2023'
$newDb = New-SignatureList 'Microsoft Windows Production PCA 2011', 'Microsoft Corporation UEFI CA 2011', 'Windows UEFI CA 2023', 'Microsoft UEFI CA 2023', 'Microsoft Option ROM UEFI CA 2023'
$global:sb = $true
$cases = @(
    @('old firmware, not started', $oldKek, $oldDb, 'NotStarted', 0, 0, 'Pending*', 4),
    @('started, no error', $oldKek, $newDb, 'InProgress', 0, 1, 'In progress', 1),
    @('KEK rejected by firmware', $oldKek, $newDb, 'InProgress', 0x80070013, 1, 'Blocked*', 1),
    @('all certificates, old boot manager', $newKek, $newDb, 'InProgress', 0, 1, 'Almost*', 0),
    @('finished', $newKek, $newDb, 'Updated', 0, 2, 'Done', 0),
    @('finished, no third-party CA in 2011', $newKek, $winDb, 'Updated', 0, 2, 'Done', 0),
    @('registry says Updated, KEK missing', $oldKek, $newDb, 'Updated', 0, 2, 'Pending*', 1),
    @('shipped with 2023, no status', $newKek, $newDb, $null, 0, 0, 'Check*', 0)
)
foreach ($c in $cases) {
    $global:fw = @{ KEK = $c[1]; db = $c[2] }
    Set-State $c[3] $c[4] $c[5]
    $r = & $s
    $n = @($r.Missing -split '; ' | Where-Object { $_ }).Count
    Check "$($c[0]) -> $($r.Verdict) | missing $n | $($r.Error)" ($r.Verdict -like $c[6] -and $n -eq $c[7] -and -not $r.Problem)
}
$global:sb = $false; $r = & $s
Check "Secure Boot off -> $($r.Verdict)" ($r.Verdict -like 'Not applicable*')
$global:sb = $true; $global:fw = @{ KEK = [byte[]](1..40); db = $newDb }; $r = & $s
Check "corrupt data -> $($r.Verdict)" ($r.Verdict -like 'Unknown*')
exit $script:bad
