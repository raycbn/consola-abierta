$ErrorActionPreference = 'Stop'; "### $((Get-CimInstance Win32_OperatingSystem).Caption)"
& "$PSScriptRoot\tls-report.ps1" | Format-Table -AutoSize | Out-String
$root = 'HKLM:\SYSTEM\CurrentControlSet\Control\SecurityProviders\SCHANNEL'; "EventLogging before: $((Get-ItemProperty $root).EventLogging)"; Set-ItemProperty $root EventLogging 7 -Type DWord
$cert = New-SelfSignedCertificate -DnsName localhost -CertStoreLocation Cert:\LocalMachine\My
if (-not (Get-WindowsFeature Web-Server).Installed) { Install-WindowsFeature Web-Server -IncludeManagementTools | Out-Null }
Install-WindowsFeature Web-Http-Logging, Web-Custom-Logging | Out-Null; Import-Module WebAdministration; Start-Service W3SVC; New-WebSite LabTls -Port 8443 -Ssl -PhysicalPath C:\inetpub\wwwroot -Force | Out-Null; (Get-WebBinding LabTls).AddSslCertificate($cert.Thumbprint, 'My')
Set-Content C:\inetpub\wwwroot\t.txt hi
# IIS writes the protocol of each request when this field is on
New-ItemProperty IIS:\Sites\LabTls -Name logFile.customFields.collection -Value @{ logFieldName = 'crypt-protocol'; sourceName = 'CRYPT_PROTOCOL'; sourceType = 'ServerVariable' } | Out-Null; "custom field: $(@((Get-ItemProperty IIS:\Sites\LabTls -Name logFile.customFields.collection)).logFieldName)"
Start-Sleep 5
function Try-Tls($name, $p) { try { $c = New-Object Net.Sockets.TcpClient('localhost', 8443); $s = New-Object Net.Security.SslStream($c.GetStream(), $false, { $true }); $s.AuthenticateAsClient('localhost', $null, $p, $false); $b = [Text.Encoding]::ASCII.GetBytes("GET /t.txt HTTP/1.1`r`nHost: localhost`r`nConnection: close`r`n`r`n"); $s.Write($b, 0, $b.Length); $x = New-Object byte[] 100; $null = $s.Read($x, 0, 100); "$name connected as $($s.SslProtocol)"; $c.Close() } catch { "$name refused: $($_.Exception.InnerException.Message)" } }
Try-Tls 'TLS 1.0' 192; Try-Tls 'TLS 1.1' 768; Try-Tls 'TLS 1.2' 3072
"-- enable old ones, as an old server would have them"
foreach ($p in 'TLS 1.0', 'TLS 1.1') { foreach ($side in 'Server', 'Client') { $k = "$root\Protocols\$p\$side"; New-Item $k -Force | Out-Null; Set-ItemProperty $k Enabled 1 -Type DWord; Set-ItemProperty $k DisabledByDefault 0 -Type DWord } }
iisreset | Out-Null; Start-Sleep 5
Try-Tls 'TLS 1.0' 192; Try-Tls 'TLS 1.1' 768; Try-Tls 'TLS 1.2' 3072
Start-Sleep 3; $e = Get-WinEvent -FilterHashtable @{ LogName = 'System'; ProviderName = 'Schannel' } -MaxEvents 40 -ErrorAction SilentlyContinue; $e | Group-Object Id | Format-Table Count, Name | Out-String; ($e | Where-Object Id -eq 36880 | Select-Object -First 1).ToXml()
& "$PSScriptRoot\tls-report.ps1" | Where-Object Kind -eq Used | Format-Table -AutoSize | Out-String
netsh http flush logbuffer | Out-Null; Start-Sleep 8; $dir = [Environment]::ExpandEnvironmentVariables((Get-ItemProperty IIS:\Sites\LabTls -Name logFile.directory).Value) + "\W3SVC$((Get-Website LabTls).id)"; "log dir $dir"; Get-ChildItem $dir | ForEach-Object { $_.Name; Get-Content $_.FullName | Select-Object -Last 8 }
"Off again:"; foreach ($p in 'TLS 1.0', 'TLS 1.1') { Set-ItemProperty "$root\Protocols\$p\Server" Enabled 0 -Type DWord }; Try-Tls 'TLS 1.0 after disabling, no restart' 192; iisreset | Out-Null; Start-Sleep 4; Try-Tls 'TLS 1.0 after iisreset' 192
