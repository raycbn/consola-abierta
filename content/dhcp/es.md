slug: migrar-dhcp-windows-server-2025
title: Migrar DHCP a Windows Server 2025 (error 20138)
h1: Migrar DHCP a Windows Server 2025 y el error 20138 de «Network Access Protection»
description: Import-DhcpServer da el error 20138 en Windows Server 2025. Qué es, por qué puede dejarte sin ámbitos y cómo migrar DHCP con concesiones. Probado.
deck: La orden de importar se queja de una función que ya no existe. Si tu script se para con el primer error, el servidor nuevo se queda vacío.
crumb: Migrar DHCP
labels: Systems & Infrastructure · IT Operations
topics: systems-infrastructure it-operations
read: 4 min
date: 2026-12-30
summary: El error reproducido, por qué ocurre, cómo importar bien y la comprobación que lo demuestra.
status: Exportación, error e importación reproducidos en Windows Server 2022 y 2025
aside: Producto = Servidor DHCP de Windows | Error = 20138, Network Access Protection | Audiencia = Administración de sistemas · Redes | Riesgo principal = Dos servidores repartiendo a la vez, o ninguno | Validación = Probado en laboratorio público, en un solo servidor
next: Del mismo servidor | Migrar los archivos | /es/analisis/migrar-servidor-archivos/ | Dos copias y una comparación. || Si vienes de 2016 | Qué hacer con cada servidor | /es/analisis/fin-soporte-windows-server-2016/ | El soporte acaba el 12 de enero. || Otros códigos | Errores de Windows Update | /es/errores-windows-update/ | Qué significa y qué mirar.
---
> **En resumen** En Windows Server 2025, `Import-DhcpServer` muestra el error 20138, pero sigue e importa todo. Solo falla de verdad si tu consola o tu script se detienen con el primer error. Importa con `-ErrorAction SilentlyContinue`, guarda los errores y comprueba el resultado.

## El error {#error | El error}
```
Import-DhcpServer : Failed to set server configuration on DHCP server SRV-NUEVO. :
Network Access Protection is not supported by the server. (20138)
```
Network Access Protection, NAP, era una función antigua para revisar los equipos antes de darles red. El archivo exportado sigue llevando sus campos, aunque estén desactivados. Windows Server 2025 los rechaza.
Lo reprodujimos con un archivo exportado en el propio Windows Server 2025. En Windows Server 2022 no sale.
| Cómo se importa | Resultado en Windows Server 2025 |
|---|---|
| Con `$ErrorActionPreference = 'Stop'` o `-ErrorAction Stop` | Se para en el error: **0 ámbitos** |
| Sin parar en los errores | Dos avisos 20138 y **todo importado** |
| Quitando los campos de NAP del archivo | No se puede: el archivo deja de ser válido |

## Prepara {#prepare | Preparar}
1. Instala el papel en el servidor nuevo: `Install-WindowsFeature DHCP -IncludeManagementTools`.
2. Baja el tiempo de concesión unos días antes, si es largo. Los equipos volverán antes a preguntar.
3. Apunta quién reenvía las peticiones: los routers con «IP helper» apuntan a la dirección vieja.
4. ¿Tienes conmutación por error entre dos servidores? Sigue [la guía de Microsoft para ese caso](https://learn.microsoft.com/en-us/windows-server/networking/technologies/dhcp/migrate-existing-dhcp-failover).

## Exporta e importa {#move | El traslado}
En la ventana. Primero, en el servidor viejo:
```
# Exporta. No cambia nada todavía.
Export-DhcpServer -File C:\dhcp\dhcp.xml -Leases -Force
# Deja de repartir, para que nadie reciba una dirección que el nuevo no conoce.
Stop-Service DHCPServer; Set-Service DHCPServer -StartupType Disabled
```
Copia el archivo al servidor nuevo y allí:
```
# Cambia el servidor DHCP local.
New-Item -ItemType Directory C:\dhcp -Force | Out-Null
Import-DhcpServer -File C:\dhcp\dhcp.xml -BackupPath C:\dhcp\antes -Leases -Force -ErrorAction SilentlyContinue -ErrorVariable problemas
$problemas | ForEach-Object FullyQualifiedErrorId | Sort-Object -Unique
```
Si en esa lista solo sale `DHCP 20138`, es el aviso conocido. **Si sale otro, para y léelo.**

## Comprueba {#verify | Comprobar}
Lanza esto en los dos servidores y compara. Solo lee:
```
Get-DhcpServerv4Scope | ForEach-Object {
  [pscustomobject]@{
    Ambito     = $_.ScopeId; Estado = $_.State
    Reservas   = @(Get-DhcpServerv4Reservation -ScopeId $_.ScopeId).Count
    Concesiones = @(Get-DhcpServerv4Lease -ScopeId $_.ScopeId -AllLeases).Count
    Opciones   = @(Get-DhcpServerv4OptionValue -ScopeId $_.ScopeId -All).Count
  }
}
Get-DhcpServerv4OptionValue -All | Select-Object OptionId, Name, Value
```
En la prueba comparamos ámbitos, opciones, exclusiones, reservas y concesiones: idénticos antes y después.

## Ponlo en marcha {#golive | En marcha}
1. Autorízalo en el dominio: `Add-DhcpServerInDC`. Quita la autorización del viejo con `Remove-DhcpServerInDC`.
2. Cambia los routers que reenvían peticiones.
3. En un equipo: `ipconfig /release`, `ipconfig /renew`, y mira en `ipconfig /all` qué servidor contestó.
4. Si algo va mal, para el nuevo, activa el viejo y vuelve a autorizarlo.

## Lo que no hemos probado {#limits | Límites}
- Dos servidores distintos: exportamos, vaciamos e importamos en el mismo. Un archivo de [Windows Server 2016](/es/analisis/fin-soporte-windows-server-2016/) o 2022 importado en 2025 debería comportarse igual, pero no lo hemos visto.
- La autorización en un dominio, IPv6, la conmutación por error y las directivas.

## Fuentes {#sources | Fuentes}
Leídas el 30 de diciembre de 2026.
- [Microsoft: Import-DhcpServer](https://learn.microsoft.com/en-us/powershell/module/dhcpserver/import-dhcpserver): parámetros.
- [Microsoft: migrar un servidor DHCP](https://learn.microsoft.com/en-us/windows-server/networking/technologies/dhcp/migrate-dhcp-server): el otro método, con las herramientas de migración, y la vuelta atrás.
- [Consola Abierta: laboratorio](https://github.com/raycbn/consola-abierta/tree/main/labs/guides-ops): `lab-dhcp.ps1`, con el error reproducido.
