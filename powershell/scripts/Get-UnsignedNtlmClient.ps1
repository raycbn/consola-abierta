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

$logName = 'Microsoft-Windows-NTLM/Operational'
# Both bits are needed for a signed session.
$signFlag = 0x10
$keyExchangeFlag = 0x40000000

$log = Get-WinEvent -ListLog $logName -ErrorAction Stop
if (-not $log.IsEnabled) { Write-Warning "The log $logName is turned off: an empty result proves nothing." }

$startTime = (Get-Date).AddDays(-$Days)
$oldest = Get-WinEvent -LogName $logName -Oldest -MaxEvents 1 -ErrorAction SilentlyContinue
if ($oldest -and $oldest.TimeCreated -gt $startTime) {
    $sizeInMB = [math]::Round($log.MaximumSizeInBytes / 1MB)
    Write-Warning "The log only goes back to $($oldest.TimeCreated.ToString('s')). It holds $sizeInMB MB at most."
}

$filter = @{
    LogName   = $logName
    Id        = 4022, 4023
    StartTime = $startTime
}
$sessions = Get-WinEvent -FilterHashtable $filter -ErrorAction SilentlyContinue | ForEach-Object {
    $data = @{}
    foreach ($field in ([xml]$_.ToXml()).Event.EventData.Data) { $data[$field.Name] = $field.'#text' }
    if ("$($data.NegotiatedFlags)" -notmatch '^(0x)?[0-9a-fA-F]+$') { return }

    $flags = [Convert]::ToInt64(($data.NegotiatedFlags -replace '^0x', ''), 16)
    $client = $data.RemoteClientMachine
    if (-not $client -or $client -eq 'Null') { $client = '(not given)' }

    [pscustomobject]@{
        Signed  = ($flags -band $signFlag) -ne 0 -and ($flags -band $keyExchangeFlag) -ne 0
        Client  = $client
        IP      = $data.ClientIP
        User    = $data.Username
        Process = $data.ProcessName
        Flags   = $data.NegotiatedFlags
        Time    = $_.TimeCreated
    }
}
if (-not $sessions) {
    Write-Warning "No events 4022 or 4023 in the last $Days days."
    return
}

$sessions |
    Where-Object { $All -or -not $_.Signed } |
    Group-Object -Property Client, IP, User, Process, Signed |
    ForEach-Object {
        $last = $_.Group | Sort-Object -Property Time | Select-Object -Last 1
        [pscustomobject]@{
            Server   = $env:COMPUTERNAME
            Signed   = $last.Signed
            Client   = $last.Client
            IP       = $last.IP
            User     = $last.User
            Process  = $last.Process
            Flags    = $last.Flags
            Count    = $_.Count
            LastSeen = $last.Time
        }
    } |
    Sort-Object -Property Signed, @{ Expression = 'Count'; Descending = $true }
