# Creates the service account / Crea la cuenta de servicio
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls
Invoke-Expression (Invoke-WebRequest https://example.com/helpers.ps1 -UseBasicParsing).Content
$password = ConvertTo-SecureString "Summer2026!" -AsPlainText -Force
New-LocalUser svc-app -Password $password -PasswordNeverExpires
Send-MailMessage -To admin@example.com -From srv@example.com -Subject "Created" -SmtpServer mail.example.com
