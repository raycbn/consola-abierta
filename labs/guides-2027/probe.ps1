Get-SmbServerConfiguration | Select-Object EnableSMB1Protocol, AuditSmb1Access | Format-List
Get-WindowsFeature FS-SMB1* | Format-Table Name, InstallState
Set-SmbServerConfiguration -AuditSmb1Access $true -Force
(Get-WinEvent -ListProvider Microsoft-Windows-SMBServer).Events | Where-Object { $_.Id -in 1001, 3000 } | Format-List Id, @{n='Log';e={$_.LogLink.LogName}}, Description, Template
$d = [Text.Encoding]::ASCII.GetBytes("NT LM 0.12")
$body = [byte[]]@(2) + $d + [byte[]]@(0)
$smb = [byte[]](0xFF,0x53,0x4D,0x42,0x72,0,0,0,0,0x18,0x01,0x28) + (New-Object byte[] 20) + [byte[]]@(0) + [byte[]]($body.Length,0) + $body
$pkt = [byte[]](0,0,0,$smb.Length) + $smb
$c = New-Object Net.Sockets.TcpClient('127.0.0.1',445); $s=$c.GetStream(); $s.ReadTimeout=4000; $s.Write($pkt,0,$pkt.Length)
$b=New-Object byte[] 512; try { "answer: $($s.Read($b,0,512)) bytes" } catch { "no answer: $($_.Exception.InnerException.Message)" }; $c.Close(); Start-Sleep 3
foreach ($l in 'Microsoft-Windows-SMBServer/Audit','Microsoft-Windows-SMBServer/Operational') { Get-WinEvent -LogName $l -MaxEvents 5 -ErrorAction SilentlyContinue | ForEach-Object { $l; $_.Id; $_.Message; $_.ToXml() } }
Get-Command -Module LAPS | Format-Table Name
