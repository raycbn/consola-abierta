@echo off
rem First start: no automatic updates, no sleep, and the agent at every start.
reg add "HKLM\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate\AU" /v NoAutoUpdate /t REG_DWORD /d 1 /f
rem After a forced restart, start Windows and not the repair screen.
bcdedit /set {default} recoveryenabled No
bcdedit /set {default} bootstatuspolicy IgnoreAllFailures
powercfg /change standby-timeout-ac 0
rem Every minute, and only one at a time: a start that is missed does not leave the machine silent.
schtasks /create /tn LabAgent /sc minute /mo 1 /ru SYSTEM /rl HIGHEST /tr "powershell.exe -NoProfile -ExecutionPolicy Bypass -File C:\lab\agent.ps1" /f
powershell.exe -NoProfile -Command "$s = New-ScheduledTaskSettingsSet -ExecutionTimeLimit 0 -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew -StartWhenAvailable; Set-ScheduledTask LabAgent -Settings $s"
