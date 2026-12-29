slug: certificados-windows-update-2027
title: Certificados de Windows Update en 2027
h1: Los certificados de Windows Update caducan en mayo y junio de 2027: qué servidores se quedan sin parches
description: El 17 de mayo y el 19 de junio de 2027 caducan certificados de Windows Update. Qué actualización necesita cada servidor y qué pasa si usas WSUS.
deck: Un servidor al día no tiene que hacer nada. El que nadie parchea desde hace meses perderá justo el canal por el que podría ponerse al día.
crumb: Certificados de Windows Update
labels: Systems & Infrastructure · IT Operations
topics: systems-infrastructure it-operations
read: 4 min
date: 2026-12-29
summary: Tabla por versión, la excepción de WSUS, cómo encontrar servidores atrasados y qué hacer si llegas tarde.
status: Documentación oficial contrastada · comando de comprobación probado en Windows Server 2022 y 2025
aside: Producto = Windows Server y Windows cliente | Fechas límite = 17 de mayo y 19 de junio de 2027 | Audiencia = Administración de sistemas | Riesgo principal = Servidores olvidados que pierden Windows Update | Validación = Documentación oficial contrastada
next: También en 2027 | Todas las fechas límite de Microsoft | /es/analisis/fechas-limite-microsoft-2027/ | Calendario para servidores, con archivo para tu agenda. || En mayo también | Firma NTLM obligatoria | /es/analisis/firma-ntlm-obligatoria-mayo-2027/ | Un script encuentra los clientes que quedarán fuera. || Si usas WSUS | Inventario de WSUS | /es/recursos/inventario-wsus-powershell/ | Script de solo lectura para ver equipos y aprobaciones.
---
> **En resumen** Los servidores que se actualizan directamente desde Windows Update necesitan un parche mínimo antes de la fecha de su versión: 17 de mayo de 2027 para Windows Server 2016 y 2019, y 19 de junio para 2022 y 2025. Los que reciben parches de WSUS no están afectados.

## Qué necesita cada versión {#versions | Por versión}
Windows comprueba con certificados que habla con un servidor auténtico de Microsoft. Algunos caducan en 2027 y sus sustitutos ya se han repartido con las actualizaciones mensuales. [Este es el mínimo](https://techcommunity.microsoft.com/blog/windows-itpro-blog/prepare-for-windows-update-certificate-rotation-in-2027/4562463) que hace falta:
| Versión | Actualización mínima | Antes del |
|---|---|---|
| Windows Server 2016 y 2019 | Seguridad de julio de 2026 | 17 de mayo de 2027 |
| Windows Server 2022 | Seguridad de julio de 2026 | 19 de junio de 2027 |
| Windows Server 2025 y Windows 11 24H2 | Seguridad de septiembre de 2025 | 19 de junio de 2027 |
| Otras versiones de Windows 11 y Windows 10 con soporte | Seguridad de julio de 2026 | 19 de junio de 2027 |
| Windows 11 25H2 y posteriores | Ninguna | — |
| Versiones sin soporte | Cambiar a una versión con soporte | Pierden Windows Update |
Las actualizaciones son acumulativas: cualquiera posterior a la indicada también vale. Traducido al número que enseña Windows, tu servidor cumple si tiene esta versión o una mayor:
| Windows Server | Versión mínima | Actualización |
|---|---|---|
| 2016 | `14393.9339` | KB5099535 |
| 2019 | `17763.9020` | KB5099538 |
| 2022 | `20348.5386` | KB5099540 |
| 2025 | `26100.6584` | KB5065426 |

No los confundas con [los certificados de Secure Boot](/es/analisis/certificados-secure-boot-windows-server/), que están en el firmware y se actualizan aparte.

## Si usas WSUS u otra herramienta {#wsus | Si usas WSUS}
- **WSUS:** Microsoft dice que el cambio no se aplica a los equipos que reciben de ahí sus actualizaciones. Ojo con las excepciones: un servidor que no aplica la directiva y sale directo a Windows Update sí está afectado.
- **Herramientas de terceros:** pregunta si usan Windows Update por debajo para detectar o descargar. Si lo hacen, cuenta como conexión directa.
- **Servidores sin internet:** no usan ese canal, así que no pierden nada.
Para saber de dónde saca un servidor sus parches:
```
# Solo lectura. Si UseWUServer vale 1, usa WSUS.
$ruta = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate'
Get-ItemProperty $ruta -ErrorAction SilentlyContinue | Select-Object WUServer
Get-ItemProperty "$ruta\AU" -ErrorAction SilentlyContinue | Select-Object UseWUServer
```

## Encuentra los servidores atrasados {#find | Encontrarlos}
```
# Solo lectura. Versión exacta y fecha del último parche instalado.
$v = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion'
$p = Get-HotFix | Sort-Object InstalledOn -Descending | Select-Object -First 1
[pscustomobject]@{ Servidor = $env:COMPUTERNAME; Version = "$($v.CurrentBuild).$($v.UBR)"; Parche = $p.HotFixID; Fecha = $p.InstalledOn }
```
Compara `Version` con la tabla de arriba. Los números salen del [historial de Windows Server](https://learn.microsoft.com/windows/release-health/windows-server-release-info). La fecha del último parche te dice, además, cuánto tiempo lleva sin atención.
Mira sobre todo donde nadie mira: plantillas de máquinas virtuales, servidores apagados, copias que se restauran en una prueba y el centro de recuperación.
> **El caso que duele** Restauras en julio de 2027 una copia de hace un año. El servidor arranca, pero no puede conectar con Windows Update y le faltan doce meses de parches. Guarda a mano la última actualización acumulativa de cada versión.

## Si llegas tarde {#late | Si llegas tarde}
No es definitivo. Descarga la actualización acumulativa del Catálogo de Microsoft Update, instálala a mano o con tu herramienta de gestión, y la conexión vuelve.
Windows Server 2016 es distinto: [pierde el soporte el 12 de enero](/es/analisis/fin-soporte-windows-server-2016/), cuatro meses antes. Solo seguirá recibiendo parches con ESU.

> **¿Tienes muchos servidores?** La [Revisión 2027](/es/revision-2027/) (49 €) los mira todos, ordena lo que caduca y comprueba el plan que escriba tu IA.

## Fuentes y límites {#sources | Fuentes}
- [Microsoft — Rotación de certificados de Windows Update en 2027](https://techcommunity.microsoft.com/blog/windows-itpro-blog/prepare-for-windows-update-certificate-rotation-in-2027/4562463): anuncio del 8 de octubre de 2026.
- [Aviso MC1491763](https://mc.merill.net/message/MC1491763): copia pública del mensaje de Microsoft 365, con la tabla y la excepción de WSUS.
- [Microsoft — Información de versiones de Windows Server](https://learn.microsoft.com/windows/release-health/windows-server-release-info): qué actualización corresponde a cada número.
Revisión: 29 de diciembre de 2026. El caso de la copia restaurada es un ejemplo, no un incidente real.
