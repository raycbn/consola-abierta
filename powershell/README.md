# Consola Abierta: read-only scripts for Windows Server

![Windows Server 2025](https://consolaabierta.com/assets/badges/windows-server-2025.svg) ![Windows Server 2022](https://consolaabierta.com/assets/badges/windows-server-2022.svg)

Scripts and a small PowerShell module for people who run Windows servers. They **only read**, and **nothing about your servers is sent anywhere**. Read them before you run them. [Español más abajo](#en-español).

## Which security fixes is this computer missing?

```powershell
Install-Module ConsolaAbierta -Scope CurrentUser   # from the PowerShell Gallery

Test-CAPatchLevel                                             # this server or PC
Get-CABuild -ComputerName SRV1, SRV2 | Test-CAPatchLevel      # several, with PowerShell remoting
Get-CASupportDate | Where-Object DaysLeft -lt 365             # what loses support within a year
Get-CADeadline                                                # dates on which something stops working
```

`Test-CAPatchLevel` counts the fixes published after that build, names the flaws that CISA lists as exploited and gives the update to install. It downloads [open data](https://consolaabierta.com/en/open-data/) rebuilt every day from Microsoft and CISA. Without internet, copy `exposure.json`, `workstations.json` and `support-dates.json` to a folder and use `-DataPath`.

It covers Windows Server 2016 to 2025, Windows 11 23H2 and later, Windows 10 22H2 and Windows 10 LTSC 2021. Read the `Note` field: it says when a version or edition no longer gets updates, or needs Extended Security Updates. Flaws that only affect 32-bit or Arm editions are not counted.

## Scripts

| Script | What it answers | Guide |
|---|---|---|
| `inventory.ps1` | Which Microsoft versions do I have, without server names | [Version checker](https://consolaabierta.com/en/version-checker/) |
| `Get-UnsignedNtlmClient.ps1` | Who will stop signing in when NTLM signing is required, in May 2027 | [Guide](https://consolaabierta.com/en/analysis/ntlm-signing-required-may-2027/) |
| `Get-SecureBootCertStatus.ps1` | Does this server have the 2023 Secure Boot certificates | [Guide](https://consolaabierta.com/en/analysis/secure-boot-certificates-windows-server/) |
| `Get-WindowsServer2028Readiness.ps1` | What do I use today that Windows Server 2028 removes | [Guide](https://consolaabierta.com/en/analysis/windows-server-2028-removed-features/) |
| `Get-Smb1Client.ps1` | Who still connects with SMBv1 (needs auditing on) | [Guide](https://consolaabierta.com/en/analysis/audit-smb1-windows-server/) |
| `Get-LapsOverdue.ps1` | Which LAPS passwords have stopped rotating | [Guide](https://consolaabierta.com/en/analysis/laps-overdue-passwords/) |
| `Find-EwsUsage.ps1` | Which local programs use EWS, which Exchange Online switches off | [Guide](https://consolaabierta.com/en/analysis/ews-exchange-online-april-2027/) |
| `Get-WsusInventory.ps1` | What depends on WSUS before you replace it | [Guide](https://consolaabierta.com/en/resources/wsus-inventory-powershell/) |
| `Get-SqlInstanceSupport.sql` | Version, patch level and size of each SQL Server instance | [Guide](https://consolaabierta.com/en/analysis/sql-server-2017-end-of-support/) |

## What has been tested

The [Test workflow](../.github/workflows/module.yml) runs on Windows Server 2022 and 2025 and on Windows 11 (Arm), with Windows PowerShell 5.1 and PowerShell 7. It runs the module and the four scripts that work on any server. The rest need a domain, WSUS or SQL Server: each guide says how they were tested and what was not. Windows Server 2016 and 2019 have not been tested here.

Something wrong? Open an issue with the output, **without server names or addresses**.

## Made with AI assistance

The scripts and the module are written with the help of Claude, an AI model by Anthropic. The section above says what has been tested and what has not. Read them before you run them.

## En español

Scripts y un módulo pequeño de PowerShell para quienes administran Windows. **Solo leen** y **no envían nada de tus servidores**. Léelos antes de ejecutarlos.

```powershell
Install-Module ConsolaAbierta -Scope CurrentUser   # desde la PowerShell Gallery
Test-CAPatchLevel                 # qué correcciones le faltan a este servidor o PC
Get-CASupportDate 'SQL Server*'   # fin de soporte
Get-CADeadline -Language es       # fechas en las que algo deja de funcionar
```

Las guías, con el paso a paso y lo que no se ha probado, están en [consolaabierta.com](https://consolaabierta.com/). Si prefieres no instalar nada, usa el [comprobador de versiones](https://consolaabierta.com/es/comprobador-versiones/) o [pega tu systeminfo](https://consolaabierta.com/es/systeminfo-parches-pendientes/).

Los scripts y el módulo se escriben con ayuda de Claude, una IA de Anthropic.

## Licence

MIT. Independent project: not affiliated with Microsoft or CISA.
