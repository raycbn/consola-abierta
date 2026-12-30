$ProgressPreference = 'SilentlyContinue'; $ErrorActionPreference = 'Stop'
$v = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion'; "$($v.CurrentBuild).$($v.UBR) $($v.ProductName)"
Install-WindowsFeature AD-Domain-Services, DNS, DHCP, FS-FileServer, Web-Server, Web-Asp-Net45, Web-Windows-Auth, Print-Server, Windows-Server-Backup -IncludeManagementTools | Format-List Success, ExitCode, RestartNeeded | Out-String
exit 3010
