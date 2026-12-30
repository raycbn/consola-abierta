# Runs inside the throwaway machine, as SYSTEM, at every start. It asks the host for the next job and returns its output.
$ErrorActionPreference = 'SilentlyContinue'; $ProgressPreference = 'SilentlyContinue'
[Net.WebRequest]::DefaultWebProxy = $null; [Net.ServicePointManager]::Expect100Continue = $false
"start $(Get-Date -Format s)" | Add-Content C:\lab\agent.log
$hostUrl = 'http://10.0.2.2:8000'
# A mark that a restart erases. The start time that Windows gives can move when it sets the clock.
$key = [Microsoft.Win32.Registry]::LocalMachine.CreateSubKey('SOFTWARE\LabBoot', [Microsoft.Win32.RegistryKeyPermissionCheck]::ReadWriteSubTree, [Microsoft.Win32.RegistryOptions]::Volatile)
if (-not $key.GetValue('Id')) { $key.SetValue('Id', [guid]::NewGuid().ToString('N')) }
$boot = $key.GetValue('Id')
while ($true) {
    $job = $null
    try { $job = Invoke-WebRequest "$hostUrl/next?boot=$boot" -UseBasicParsing -TimeoutSec 20 } catch { if ($_.Exception.Message -ne $said) { $said = $_.Exception.Message; $said | Add-Content C:\lab\agent.log } }
    if (-not $job -or $job.StatusCode -ne 200) { Start-Sleep 3; continue }
    $id = $job.Headers['X-Job']; $file = "C:\lab\job-$id.ps1"
    [IO.File]::WriteAllText($file, [Text.Encoding]::UTF8.GetString($job.RawContentStream.ToArray()), (New-Object Text.UTF8Encoding $true))
    & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $file > "C:\lab\out-$id.txt" 2>&1; $code = $LASTEXITCODE
    $body = [Text.Encoding]::UTF8.GetBytes([IO.File]::ReadAllText("C:\lab\out-$id.txt"))
    for ($i = 0; $i -lt 20; $i++) { try { Invoke-WebRequest "$hostUrl/done?id=$id&code=$code" -Method Post -Body $body -UseBasicParsing -TimeoutSec 60 | Out-Null; break } catch { Start-Sleep 3 } }
    # Right after a role or a domain is set up, the first request to restart can be ignored.
    if ($code -eq 3010) { while ($true) { Restart-Computer -Force; Start-Sleep 60; & shutdown.exe /r /f /t 0; Start-Sleep 120 } }
}
