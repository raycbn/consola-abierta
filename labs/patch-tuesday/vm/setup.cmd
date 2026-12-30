@echo off
rem First start: no automatic updates, no sleep, and the agent at every start.
reg add "HKLM\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate\AU" /v NoAutoUpdate /t REG_DWORD /d 1 /f
powercfg /change standby-timeout-ac 0
schtasks /create /tn LabAgent /sc onstart /ru SYSTEM /rl HIGHEST /tr "powershell.exe -NoProfile -ExecutionPolicy Bypass -File C:\lab\agent.ps1" /f
powershell.exe -NoProfile -Command "$s = New-ScheduledTaskSettingsSet -ExecutionTimeLimit 0 -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries; Set-ScheduledTask LabAgent -Settings $s"
schtasks /run /tn LabAgent
