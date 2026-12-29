<#
.SYNOPSIS
  Lists the clients that still use NTLM without signing, grouped, before Windows Server rejects them in May 2027.
.DESCRIPTION
  Read-only: reads events 4022 and 4023 of Microsoft-Windows-NTLM/Operational. Changes nothing and sends nothing.
  It reads the event data, not the text, so it also works on servers that are not in English.
  Needs Windows Server 2019 or later and administrator rights. The output holds user names and IP addresses: store it with care.
  Source: https://support.microsoft.com/help/5135557
  Consola Abierta - https://consolaabierta.com
.EXAMPLE
  .\Get-UnsignedNtlmClient.ps1 -Days 30 | Format-Table -AutoSize
.EXAMPLE
  .\Get-UnsignedNtlmClient.ps1 -Days 30 -All | Export-Csv .\ntlm.csv -NoTypeInformation -Encoding UTF8
#>
[CmdletBinding()]
param(
    [ValidateRange(1, 365)][int]$Days = 7,
    # Also list the clients that already sign.
    [switch]$All
)

$log = 'Microsoft-Windows-NTLM/Operational'
$info = Get-WinEvent -ListLog $log -ErrorAction Stop
if (-not $info.IsEnabled) { Write-Warning "The log $log is turned off: an empty result proves nothing." }
$oldest = Get-WinEvent -LogName $log -Oldest -MaxEvents 1 -ErrorAction SilentlyContinue
$from = (Get-Date).AddDays(-$Days)
if ($oldest -and $oldest.TimeCreated -gt $from) {
    Write-Warning "The log only goes back to $($oldest.TimeCreated.ToString('s')). It holds $([math]::Round($info.MaximumSizeInBytes / 1MB)) MB at most."
}

$rows = Get-WinEvent -FilterHashtable @{ LogName = $log; Id = 4022, 4023; StartTime = $from } -ErrorAction SilentlyContinue | ForEach-Object {
    $data = @{}
    foreach ($d in ([xml]$_.ToXml()).Event.EventData.Data) { $data[$d.Name] = $d.'#text' }
    $flagName = $data.Keys | Where-Object { $_ -match 'Negotiate.*Flags$|^NegotiatedFlags$|^NegFlags$' } | Select-Object -First 1
    if (-not $flagName -or "$($data[$flagName])" -notmatch '^(0x)?[0-9a-fA-F]+$') { return }
    $flags = [Convert]::ToInt64(("$($data[$flagName])" -replace '^0x', ''), 16)
    # Both bits are needed: SIGN (0x10) and KEY_EXCH (0x40000000).
    $signed = (($flags -band 0x10) -ne 0) -and (($flags -band 0x40000000) -ne 0)
    $value = { param($pattern) ($data.GetEnumerator() | Where-Object { $_.Key -match $pattern } | Select-Object -First 1).Value }
    [pscustomobject]@{
        Signed  = $signed
        Client  = & $value '^Client(Machine|Name|MachineName)$'
        IP      = & $value '^(Client)?(IP|IpAddress)$|ClientIP'
        User    = & $value '^(Client)?User(Name)?$'
        Process = & $value '^ProcessName$'
        Flags   = "$($data[$flagName])"
        Time    = $_.TimeCreated
    }
}
if (-not $rows) { Write-Warning "No events 4022 or 4023 in the last $Days days."; return }
$rows | Where-Object { $All -or -not $_.Signed } | Group-Object Client, IP, User, Process, Signed | ForEach-Object {
    $last = $_.Group | Sort-Object Time | Select-Object -Last 1
    [pscustomobject]@{ Server = $env:COMPUTERNAME; Signed = $last.Signed; Client = $last.Client; IP = $last.IP; User = $last.User; Process = $last.Process; Flags = $last.Flags; Count = $_.Count; LastSeen = $last.Time }
} | Sort-Object Signed, @{ Expression = 'Count'; Descending = $true }
