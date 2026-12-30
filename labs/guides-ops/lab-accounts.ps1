$ErrorActionPreference = 'Stop'; "### $((Get-CimInstance Win32_OperatingSystem).Caption)"
"before:"; & "$PSScriptRoot\service-accounts.ps1" | Format-Table -AutoSize | Out-String
$plain = [guid]::NewGuid().ToString('N') + 'aA1!'; New-LocalUser svc-lab -Password (ConvertTo-SecureString $plain -AsPlainText -Force) | Out-Null
$null = New-Service LabSvc -BinaryPathName 'C:\Windows\System32\svchost.exe -k lab' -StartupType Manual; & sc.exe config LabSvc obj= ".\svc-lab" password= $plain | Out-Null
Register-ScheduledTask LabTask -Action (New-ScheduledTaskAction -Execute cmd.exe -Argument '/c exit 0') -User "$env:COMPUTERNAME\svc-lab" -Password $plain | Out-Null
$iis = Get-WindowsFeature Web-Server; if (-not $iis.Installed) { Install-WindowsFeature Web-Server -IncludeManagementTools | Out-Null }
Import-Module WebAdministration; New-WebAppPool LabPool | Out-Null; Set-ItemProperty IIS:\AppPools\LabPool processModel -Value @{ userName = "$env:COMPUTERNAME\svc-lab"; password = $plain; identityType = 3 }
$r = & "$PSScriptRoot\service-accounts.ps1"; $r | Format-Table -AutoSize | Out-String
$mine = @($r | Where-Object Account -like '*svc-lab'); if (($mine.Type | Sort-Object) -join ',' -ne 'IIS pool,Scheduled task,Service') { throw 'missing one' }; if (($r | Out-String) -match [regex]::Escape($plain)) { throw 'password leaked' }; 'ACCOUNTS: PASSED'
