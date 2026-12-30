# Installs one update with the tools of Windows and asks for a restart.
$ProgressPreference = 'SilentlyContinue'; $ErrorActionPreference = 'Stop'
$folder = 'C:\lab\@@KB@@'; New-Item -ItemType Directory $folder -Force | Out-Null
$files = '@@FILES@@' -split ','
foreach ($f in $files) { (New-Object Net.WebClient).DownloadFile("http://10.0.2.2:8000/@@KB@@/$f", "$folder\$f") }
$kb = '@@KB@@'.ToLower(); $target = @($files | Where-Object { $_ -match $kb })[0]; if (-not $target) { $target = $files[-1] }
$build = [int](Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion').CurrentBuild
# Anything that is not the update itself is a prerequisite. From Windows Server 2025 on, DISM finds it in the same folder.
if ($build -ge 26100) { $r = Start-Process dism.exe "/Online /Add-Package /PackagePath:$folder\$target /Quiet /NoRestart" -Wait -PassThru }
else {
    foreach ($f in @($files | Where-Object { $_ -ne $target }) + $target) { $r = Start-Process wusa.exe "$folder\$f /quiet /norestart" -Wait -PassThru; "$f $($r.ExitCode)" }
}
"exit $($r.ExitCode)"
Remove-Item $folder -Recurse -Force
if ($r.ExitCode -notin 0, 3010) { Get-Content C:\Windows\Logs\CBS\CBS.log -Tail 25 -ErrorAction SilentlyContinue; Get-WinEvent -LogName Setup -MaxEvents 8 -ErrorAction SilentlyContinue | ForEach-Object Message; exit 1 }
exit 3010
