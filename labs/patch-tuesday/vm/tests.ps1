# The same tests before the update, after it and once it is removed. A test says what happened; it repairs nothing.
$ProgressPreference = 'SilentlyContinue'; $ErrorActionPreference = 'Stop'; $WarningPreference = 'SilentlyContinue'
$pass = '@@PASS@@'; $list = New-Object System.Collections.Generic.List[object]
for ($i = 0; $i -lt 90; $i++) { try { Import-Module ActiveDirectory; Get-ADDomain | Out-Null; if (Test-Path \\lab.test\SYSVOL\lab.test) { break } } catch { }; Start-Sleep 5 }
Start-Sleep 90  # delayed services
function Test($Name, [scriptblock]$Do) {
    try { $v = "$(& $Do)".Trim(); $list.Add([pscustomobject]@{ name = $Name; ok = $true; value = $v }) }
    catch { $list.Add([pscustomobject]@{ name = $Name; ok = $false; value = ("$($_.Exception.Message)" -replace '\s+', ' ').Trim() }) }
}
function Need($Ok, $Text) { if (-not $Ok) { throw $Text } }
$cred = New-Object Net.NetworkCredential('ana', $pass, 'LAB')
function Share($Path) { $o = cmd /c "net use $Path /user:LAB\ana $pass 2>&1"; try { Need ($LASTEXITCODE -eq 0) "$o"; Need ((Get-Content "$Path\file.txt") -eq 'hello') 'file not read'; 'read' } finally { cmd /c "net use $Path /delete /y >nul 2>&1" } }
function Ldap($Port, $Type, [bool]$Ssl, $Sign) {
    Add-Type -AssemblyName System.DirectoryServices.Protocols
    $c = New-Object DirectoryServices.Protocols.LdapConnection (New-Object DirectoryServices.Protocols.LdapDirectoryIdentifier 'lab01.lab.test', $Port)
    $c.AuthType = $Type; $c.SessionOptions.ProtocolVersion = 3; $c.SessionOptions.SecureSocketLayer = $Ssl
    if ($null -ne $Sign) { $c.SessionOptions.Signing = $Sign; $c.SessionOptions.Sealing = $Sign }
    $who = if ($Type -eq 'Basic') { New-Object Net.NetworkCredential 'ana@lab.test', $pass } else { $cred }
    try { $c.Bind($who); 'accepted' } finally { $c.Dispose() }
}
Test 'Active Directory answers' { (Get-ADDomain).DNSRoot }
Test 'Domain controller diagnosis (dcdiag)' { $o = dcdiag /test:Advertising /test:Services /test:NetLogons /test:SysVolCheck /test:KnowsOfRoleHolders /test:RidManager /test:MachineAccount 2>&1 | Out-String; $f = [regex]::Matches($o, 'failed test (\w+)') | ForEach-Object { $_.Groups[1].Value }; Need (-not $f) "failed: $($f -join ', ')"; 'passed' }
Test 'DNS resolves the domain' { @(Resolve-DnsName _ldap._tcp.dc._msdcs.lab.test -Type SRV -Server 127.0.0.1 | Where-Object Type -eq SRV)[0].NameTarget }
Test 'Shared folder by name (Kerberos)' { Share '\\lab01.lab.test\data' }
Test 'Shared folder by address (NTLM)' { Share '\\127.0.0.1\data' }
Test 'LDAP with signing' { Ldap 389 Negotiate $false $true }
Test 'LDAP without signing' { try { Ldap 389 Negotiate $false $false } catch { "refused: $($_.Exception.Message)" } }
Test 'LDAP with the password in clear' { try { Ldap 389 Basic $false $null } catch { "refused: $($_.Exception.Message)" } }
Test 'LDAPS' { Ldap 636 Basic $true $null }
Test 'Group Policy applies (gpupdate)' { $o = gpupdate /force /target:computer 2>&1 | Out-String; Need ($LASTEXITCODE -eq 0) $o; 'applied' }
Test 'A new user signs in and changes the password' { $n = 'u' + (Get-Random -Maximum 99999); New-ADUser $n -AccountPassword (ConvertTo-SecureString $pass -AsPlainText -Force) -Enabled $true; Add-Type -AssemblyName System.DirectoryServices.AccountManagement; $x = New-Object DirectoryServices.AccountManagement.PrincipalContext 'Domain', 'lab.test'; Need ($x.ValidateCredentials($n, $pass)) 'sign-in refused'; Set-ADAccountPassword $n -Reset -NewPassword (ConvertTo-SecureString "$pass-2" -AsPlainText -Force); Need ($x.ValidateCredentials($n, "$pass-2")) 'new password refused'; Remove-ADUser $n -Confirm:$false; 'done' }
Test 'DHCP serves its scope' { Need ((Get-Service DHCPServer).Status -eq 'Running') 'stopped'; "$((Get-DhcpServerv4Scope).ScopeId) $((Get-DhcpServerv4Scope).State)" }
Test 'Website with HTTPS' { (Invoke-WebRequest https://lab01.lab.test:8443/ -UseBasicParsing).Content.Trim() }
Test 'Website with Windows sign-in' { (Invoke-WebRequest http://lab01.lab.test:8081/ -UseBasicParsing -Credential (New-Object Management.Automation.PSCredential 'LAB\ana', (ConvertTo-SecureString $pass -AsPlainText -Force))).Content.Trim() }
Test 'TLS version agreed' { $c = New-Object Net.Sockets.TcpClient 'lab01.lab.test', 8443; $s = New-Object Net.Security.SslStream $c.GetStream(); $s.AuthenticateAsClient('lab01.lab.test', $null, $(if ([Environment]::OSVersion.Version.Build -lt 20348) { 'Tls, Tls11, Tls12' } else { 'None' }), $false); "$($s.SslProtocol)"; $c.Close() }
Test 'Scheduled task with its own account' { Remove-Item C:\data\task.txt -ErrorAction SilentlyContinue; schtasks /run /tn LabTask | Out-Null; for ($i = 0; $i -lt 30 -and -not (Test-Path C:\data\task.txt); $i++) { Start-Sleep 2 }; Start-Sleep 2; Need (Test-Path C:\data\task.txt) "result $((Get-ScheduledTaskInfo LabTask).LastTaskResult)"; @(Get-Content C:\data\task.txt)[-1] }
Test 'PowerShell remoting' { Invoke-Command -ComputerName lab01.lab.test -Credential (New-Object Management.Automation.PSCredential 'LAB\Administrator', (ConvertTo-SecureString $pass -AsPlainText -Force)) { whoami } }
Test 'Printing: queue and spooler' { Need ((Get-Service Spooler).Status -eq 'Running') 'spooler stopped'; "$((Get-Printer LabPrinter).Name)" }
Test 'Remote Desktop service' { (Get-Service TermService).StartType }
Test 'VBScript' { 'WScript.Echo "vbs"' | Set-Content C:\lab\x.vbs; "$(cscript //nologo C:\lab\x.vbs)" }
Test 'Shadow copy' { $r = Invoke-CimMethod Win32_ShadowCopy -MethodName Create -Arguments @{ Volume = 'C:\' }; Need ($r.ReturnValue -eq 0) "code $($r.ReturnValue)"; Get-CimInstance Win32_ShadowCopy | Where-Object ID -eq $r.ShadowID | Remove-CimInstance; 'created' }
Test 'Defender running' { $s = Get-MpComputerStatus; Need $s.AntivirusEnabled 'off'; 'on' }
Test 'Windows component store' { $o = dism /Online /Cleanup-Image /CheckHealth /English | Out-String; Need ($o -match 'No component store corruption') $o; 'healthy' }
Test 'Automatic services running' { $s = @(Get-CimInstance Win32_Service -Filter "StartMode='Auto' and State<>'Running' and DelayedAutoStart=False" | Where-Object { -not (Test-Path "HKLM:\SYSTEM\CurrentControlSet\Services\$($_.Name)\TriggerInfo") -and $_.Name -notmatch '^(edgeupdate|sppsvc|gupdate|StateRepository)' } | ForEach-Object Name); Need (-not $s.Count) "stopped: $($s -join ', ')"; 'all' }

$os = Get-CimInstance Win32_OperatingSystem; $v = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion'
function Reg($Path) { foreach ($k in @(Get-Item $Path -ErrorAction SilentlyContinue) + @(Get-ChildItem $Path -Recurse -ErrorAction SilentlyContinue)) { foreach ($n in $k.Property) { $x = $k.GetValue($n); if ($x -isnot [byte[]]) { "$($k.Name -replace '^HKEY_LOCAL_MACHINE\\', '')\$n = $($x -join ',')" } } } }
$ErrorActionPreference = 'SilentlyContinue'
$process = @{}; Get-Process | ForEach-Object { $process[$_.Id] = $_.ProcessName }
secedit /export /cfg C:\lab\sec.inf /quiet | Out-Null
$c = 'HKLM:\SYSTEM\CurrentControlSet'
$state = [ordered]@{
    services = @(Get-CimInstance Win32_Service | ForEach-Object { "$($_.Name -replace '_[0-9a-f]{4,}$', '_*') = $($_.StartMode)" } | Sort-Object -Unique)
    ports = @(Get-NetTCPConnection -State Listen | Where-Object LocalPort -lt 49152 | ForEach-Object { "$($_.LocalPort)/tcp $($process[[int]$_.OwningProcess])" } | Sort-Object -Unique)
    features = @(Get-WindowsFeature | Where-Object Installed | ForEach-Object Name) + @(Get-WindowsOptionalFeature -Online | Where-Object State -eq Enabled | ForEach-Object { "optional $($_.FeatureName)" } | Sort-Object)
    smb = @((Get-SmbServerConfiguration | Select-Object * -ExcludeProperty Cim*, PS*).PSObject.Properties | ForEach-Object { "server $($_.Name) = $($_.Value)" }) + @((Get-SmbClientConfiguration | Select-Object * -ExcludeProperty Cim*, PS*).PSObject.Properties | ForEach-Object { "client $($_.Name) = $($_.Value)" })
    tls = @((Get-TlsCipherSuite).Name) + @(Reg "$c\Control\SecurityProviders\SCHANNEL")
    security = @(Reg "$c\Control\Lsa" | Where-Object { $_ -notmatch 'LsaPid|Component Updates|ProductType|CachedMachineNames|\\FipsAlgorithmPolicy\\MDMEnabled' }) + @(Reg "$c\Services\NTDS\Parameters" | Where-Object { $_ -notmatch 'Last|Time|Epoch|Usn|Invocation|GC ' }) + @(Reg "$c\Services\Kdc") + @(Reg "$c\Services\Netlogon\Parameters") + @(Reg "$c\Services\LanmanServer\Parameters" | Where-Object { $_ -notmatch 'Guid' }) + @(Reg "$c\Control\SecureBoot") + @(Get-Content C:\lab\sec.inf | Where-Object { $_ -match '=' -and $_ -notmatch '^(Revision|signature|Unicode)' })
    audit = @(auditpol /get /category:* /r | ConvertFrom-Csv | ForEach-Object { "$($_.Subcategory) = $($_.'Inclusion Setting')" })
    firewall = @(Get-NetFirewallRule -PolicyStore ActiveStore | ForEach-Object { "$($_.Name -replace '\{.*\}', '*') $($_.Direction) $($_.Action) $($_.Enabled)" } | Sort-Object -Unique)
    tasks = @(Get-ScheduledTask | Where-Object TaskName -notlike 'Lab*' | ForEach-Object { "$($_.TaskPath)$($_.TaskName -replace 'S-1-5-[\d-]+', '*') $(if ($_.State -eq 'Disabled') { 'disabled' } else { 'enabled' })" } | Sort-Object -Unique)
    policies = @(Get-ChildItem C:\Windows\PolicyDefinitions\*.admx | ForEach-Object { "$($_.Name) $($_.Length)" })
    commands = @(Get-Module -ListAvailable | ForEach-Object { "$($_.Name) $($_.Version)" } | Sort-Object -Unique)
    files = @(Get-ChildItem C:\Windows\System32\*.exe, C:\Windows\System32\*.dll, C:\Windows\System32\drivers\*.sys | ForEach-Object { "$($_.Name) $($_.VersionInfo.FileMajorPart).$($_.VersionInfo.FileMinorPart).$($_.VersionInfo.FileBuildPart).$($_.VersionInfo.FilePrivatePart)" } | Sort-Object)
    errors = @(Get-WinEvent -FilterHashtable @{ LogName = 'System', 'Application', 'Directory Service', 'DNS Server', 'DFS Replication', 'Microsoft-Windows-Kerberos-Key-Distribution-Center/Operational'; Level = 1, 2; StartTime = $os.LastBootUpTime } | Group-Object ProviderName, Id | ForEach-Object { $e = $_.Group[0]; "$($e.ProviderName) $($e.Id): $((("$($e.Message)" -split "`n")[0]).Trim())" } | Sort-Object)
}
foreach ($k in @($state.Keys)) { $state[$k] = @($state[$k] | Where-Object { $_ } | ForEach-Object { $_.ToString() }) }  # plain text only
$ascii = [ordered]@{ build = "$($v.CurrentBuild).$($v.UBR)"; name = $v.ProductName; memoryMB = [math]::Round(($os.TotalVisibleMemorySize - $os.FreePhysicalMemory) / 1024); usedGB = [math]::Round(((Get-CimInstance Win32_LogicalDisk -Filter "DeviceID='C:'" | ForEach-Object { $_.Size - $_.FreeSpace }) / 1GB), 1); tests = $list.ToArray(); state = $state } | ConvertTo-Json -Depth 5 -Compress
[Console]::OutputEncoding = [Text.Encoding]::ASCII
'<<<JSON' + ([regex]::Replace($ascii, '[^\x20-\x7e]', { param($m) '\u{0:x4}' -f [int][char]$m.Value })) + 'JSON>>>'
