# Consola Abierta

A small **read-only PowerShell module** that says which security fixes a Windows computer is missing, plus the scripts and open data behind [consolaabierta.com](https://consolaabierta.com/en/). [Español más abajo](#en-español).

```powershell
Install-Module ConsolaAbierta -Scope CurrentUser   # from the PowerShell Gallery

Test-CAPatchLevel                                  # this server or PC
Get-CABuild -ComputerName SRV1, SRV2 | Test-CAPatchLevel
Get-CASupportDate | Where-Object DaysLeft -lt 365  # what loses support within a year
```

It covers Windows Server 2016 to 2025, Windows 11 and Windows 10. It only reads, and nothing about your computers is sent anywhere.

- **[Module and scripts](powershell/)**: commands, coverage and what has been tested.
- **[Open data](https://consolaabierta.com/en/open-data/)**: JSON and CSV, from Microsoft and CISA.
- **Guides**: in [Spanish](https://consolaabierta.com/) and [English](https://consolaabierta.com/en/).

Missing something? [Open an issue](https://github.com/raycbn/consola-abierta/issues), without server names or addresses.

## Made with AI assistance

The code and the texts are written with the help of Claude, an AI model by Anthropic. [What has been tested](powershell/README.md#what-has-been-tested), and what has not, is listed. Read any script before you run it.

## En español

Módulo de PowerShell de **solo lectura** que dice qué correcciones de seguridad le faltan a un equipo Windows, y los scripts y datos abiertos de [consolaabierta.com](https://consolaabierta.com/). No envía nada de tus equipos. El código y los textos se escriben con ayuda de Claude, una IA de Anthropic: lee cualquier script antes de ejecutarlo.

## Licence

The code in [`powershell/`](powershell/) is [MIT](powershell/LICENSE). That licence does not cover the articles and the rest of the site.

How the site is built and published: [.github/MAINTENANCE.md](.github/MAINTENANCE.md).
