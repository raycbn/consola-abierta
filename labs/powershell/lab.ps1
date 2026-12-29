# Downloads the latest 7.6 MSI, checks the published hash and installs it with the options of the page.
$ErrorActionPreference = 'Stop'
$x = ((Get-Content assets/data/powershell.json -Raw -Encoding UTF8 | ConvertFrom-Json).versions | Where-Object v -like '7.6.*')[0]
$file = "PowerShell-$($x.v)-win-x64.msi"; Set-Location $env:TEMP
$ProgressPreference = 'SilentlyContinue'
Invoke-WebRequest -UseBasicParsing "https://github.com/PowerShell/PowerShell/releases/download/v$($x.v)/$file" -OutFile $file
if ((Get-FileHash .\$file -Algorithm SHA256).Hash -eq $x.sha256.x64) { "PASS hash of $file" } else { throw 'FAIL hash' }
"Signature: $((Get-AuthenticodeSignature .\$file).Status), $((Get-AuthenticodeSignature .\$file).SignerCertificate.Subject)"
Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*' | Where-Object DisplayName -like 'PowerShell 7*' | ForEach-Object { "Before: $($_.DisplayName)"; Start-Process msiexec.exe -Wait -ArgumentList "/x $($_.PSChildName) /quiet" }
if (Test-Path "$env:ProgramFiles\PowerShell\7\pwsh.exe") { throw 'The image version is still there' }
$p = Start-Process msiexec.exe -Wait -PassThru -ArgumentList "/package $file /quiet ADD_PATH=1 USE_MU=1 ENABLE_MU=1"
"msiexec exit code: $($p.ExitCode)"
$v = & "$env:ProgramFiles\PowerShell\7\pwsh.exe" -NoProfile -Command '$PSVersionTable.PSVersion.ToString()'
if ($v -eq $x.v) { "PASS installed $v on $((Get-CimInstance Win32_OperatingSystem).Caption), Windows PowerShell is still $($PSVersionTable.PSVersion)" } else { throw "FAIL $v" }
