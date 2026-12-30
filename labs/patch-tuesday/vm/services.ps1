# A small company in one server: accounts, a share, DHCP, a website with HTTPS, a printer and a task with its own account.
$ProgressPreference = 'SilentlyContinue'; $ErrorActionPreference = 'Stop'; $WarningPreference = 'SilentlyContinue'
for ($i = 0; $i -lt 90; $i++) { try { Import-Module ActiveDirectory; Get-ADDomain | Out-Null; if (Test-Path \\lab.test\SYSVOL) { break } } catch { }; Start-Sleep 5 }
$secret = ConvertTo-SecureString '@@PASS@@' -AsPlainText -Force
foreach ($n in 'ana', 'svc-task') { New-ADUser $n -SamAccountName $n -UserPrincipalName "$n@lab.test" -AccountPassword $secret -Enabled $true -PasswordNeverExpires $true }
Add-ADGroupMember 'Backup Operators' ana, svc-task
New-Item -ItemType Directory C:\data, C:\web -Force | Out-Null; 'hello' | Set-Content C:\data\file.txt; 'hello web' | Set-Content C:\web\index.html
New-SmbShare data -Path C:\data -FullAccess 'LAB\ana' | Out-Null
# DHCP only serves from a fixed address.
$card = (Get-NetAdapter | Where-Object Status -eq Up)[0].InterfaceIndex
Set-NetIPInterface -InterfaceIndex $card -Dhcp Disabled; Get-NetIPAddress -InterfaceIndex $card -AddressFamily IPv4 -ErrorAction SilentlyContinue | Remove-NetIPAddress -Confirm:$false
New-NetIPAddress -InterfaceIndex $card -IPAddress 10.0.2.15 -PrefixLength 24 -DefaultGateway 10.0.2.2 -ErrorAction SilentlyContinue | Out-Null; Set-DnsClientServerAddress -InterfaceIndex $card -ServerAddresses 127.0.0.1
Add-DhcpServerInDC -ErrorAction SilentlyContinue; Add-DhcpServerv4Scope -Name lab -StartRange 10.9.0.10 -EndRange 10.9.0.99 -SubnetMask 255.255.255.0
$cert = New-SelfSignedCertificate -DnsName lab01.lab.test, lab01 -CertStoreLocation Cert:\LocalMachine\My
$store = New-Object Security.Cryptography.X509Certificates.X509Store 'Root', 'LocalMachine'; $store.Open('ReadWrite'); $store.Add($cert); $store.Close()
Import-Module WebAdministration
New-Website lab -Port 8443 -Ssl -PhysicalPath C:\web | Out-Null; New-Item 'IIS:\SslBindings\0.0.0.0!8443' -Value $cert | Out-Null
New-Website labwin -Port 8081 -PhysicalPath C:\web | Out-Null
Set-WebConfigurationProperty -Filter /system.webServer/security/authentication/anonymousAuthentication -Name enabled -Value false -PSPath IIS:\ -Location labwin
Set-WebConfigurationProperty -Filter /system.webServer/security/authentication/windowsAuthentication -Name enabled -Value true -PSPath IIS:\ -Location labwin
Add-Printer -Name LabPrinter -DriverName 'Microsoft Print To PDF' -PortName 'PORTPROMPT:' -ErrorAction SilentlyContinue
'Get-Date | Set-Content C:\data\task.txt; whoami | Add-Content C:\data\task.txt' | Set-Content C:\lab\task.ps1
icacls C:\data /grant 'LAB\svc-task:(OI)(CI)M' | Out-Null; icacls C:\lab\task.ps1 /grant 'LAB\svc-task:R' | Out-Null
schtasks /create /tn LabTask /sc daily /st 03:00 /ru LAB\svc-task /rp '@@PASS@@' /tr "powershell.exe -NoProfile -ExecutionPolicy Bypass -File C:\lab\task.ps1" /f
Set-NetFirewallProfile -Profile Domain, Private, Public -Enabled True
exit 3010
