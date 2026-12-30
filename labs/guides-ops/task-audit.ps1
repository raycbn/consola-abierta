# Read-only / Solo lectura. Scheduled tasks that start Windows PowerShell 5.1, and what in their script PowerShell 7 does not have.
param([string]$TaskPath = '\*')
$gone = 'Get-WmiObject|gwmi|Invoke-WmiMethod|Set-WmiInstance|Register-WmiEvent|(?:Get|Write|New|Clear)-EventLog|Register-ScheduledJob|Add-PSSnapin|New-WebServiceProxy|^\s*workflow\s|-Encoding\s+Byte|(?:Get|Start|Test)-DscConfiguration'
Get-ScheduledTask -TaskPath $TaskPath | Where-Object { $_.TaskPath -notlike '\Microsoft\*' } | ForEach-Object {
  $task = $_
  foreach ($a in $task.Actions | Where-Object { $_.Execute -match 'powershell(\.exe)?"?$' }) {
    $file = if ($a.Arguments -match '-f(?:ile)?\s+(?:"([^"]+)"|(\S+))') { [Environment]::ExpandEnvironmentVariables("$($Matches[1])$($Matches[2])") }
    $found = if ($file -and (Test-Path -LiteralPath $file)) { (Select-String -LiteralPath $file -Pattern $gone | ForEach-Object { "$($_.LineNumber): $($_.Matches[0].Value.Trim())" }) -join '; ' }
    [pscustomobject]@{
      Task = $task.TaskPath + $task.TaskName; State = $task.State; RunAs = $task.Principal.UserId; LastResult = (Get-ScheduledTaskInfo $task).LastTaskResult
      Script = if ($file) { $file } else { $a.Arguments }; NotIn7 = if ($found) { $found } elseif (-not $file) { 'Inline command: read it' } elseif (-not (Test-Path -LiteralPath $file)) { 'Script not readable from here' } else { '' }
    }
  }
}
