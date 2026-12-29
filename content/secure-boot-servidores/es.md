slug: certificados-secure-boot-windows-server
title: Certificados Secure Boot en Windows Server
h1: Certificados de Secure Boot en Windows Server: cómo saber si tus servidores ya tienen los de 2023
description: Los certificados de Secure Boot de 2011 ya han caducado. Script de solo lectura para saber qué servidores tienen los de 2023 y pasos para actualizarlos.
deck: El valor del registro que todos consultan puede decir «Updated» en un servidor con Secure Boot apagado. Lo vimos en el laboratorio. Esta es una comprobación más fiable.
crumb: Certificados de Secure Boot
labels: Systems & Infrastructure · IT Operations
topics: systems-infrastructure it-operations
read: 6 min
date: 2026-12-29
summary: Un script de solo lectura que mira los certificados del firmware, qué significa cada resultado y qué hacer si la actualización se atasca.
status: Script probado en Windows Server 2022 y 2025 con Secure Boot apagado · los demás casos, con firmware simulado
aside: Producto = Windows Server 2012 (ESU) a 2025 | Fecha = Los tres certificados de 2011 caducaron entre junio y octubre de 2026 | Audiencia = Administración de sistemas | Riesgo principal = Dejar de recibir protecciones de arranque sin enterarse | Validación = Script probado en laboratorio público
next: Otros certificados | Certificados de Windows Update en 2027 | /es/analisis/certificados-windows-update-2027/ | Qué parche mínimo necesita cada versión. || Lo siguiente | Fechas límite de Microsoft en 2027 | /es/analisis/fechas-limite-microsoft-2027/ | Calendario para servidores, con archivo para tu agenda. || Mirando más lejos | Qué desaparece en Windows Server 2028 | /es/analisis/windows-server-2028-funciones-eliminadas/ | También exige arrancar con UEFI.
---
> **En resumen** Un servidor con los certificados de 2011 sigue arrancando y recibiendo parches, pero deja de recibir protecciones nuevas para el arranque. No te fíes solo de `UEFICA2023Status`: comprueba también que Secure Boot está encendido y qué certificados hay en el firmware. El script de esta página hace las tres cosas.

## Qué ha caducado y qué pasa ahora {#expired | Qué ha caducado}
Secure Boot (arranque seguro) solo deja arrancar programas firmados por alguien de confianza. Esa confianza son certificados guardados en el firmware de cada máquina, física o virtual. [Los de 2011 ya han caducado](https://support.microsoft.com/en-us/servicing/os/secure-boot/2025/06/windows-secure-boot-certificate-expiration-and-ca-updates):
| Certificado de 2011 | Caducó | Sustituto de 2023 |
|---|---|---|
| Microsoft Corporation KEK CA 2011 | 24 de junio de 2026 | Microsoft Corporation KEK 2K CA 2023 |
| Microsoft UEFI CA 2011 (terceros) | 27 de junio de 2026 | Microsoft UEFI CA 2023 y Microsoft Option ROM UEFI CA 2023 |
| Microsoft Windows Production PCA 2011 | 19 de octubre de 2026 | Windows UEFI CA 2023 |
No es una avería inmediata. [Según Microsoft](https://support.microsoft.com/en-US/servicing/os/secure-boot/2026/02/when-secure-boot-certificates-expire-on-windows-devices), el equipo arranca y se actualiza con normalidad, pero ya no recibe protecciones nuevas para el gestor de arranque ni para las listas de firmas revocadas.

## ¿Se actualizan solos los servidores? {#automatic | ¿Es automático?}
No cuentes con ello. Hay dos vías automáticas y es fácil confundirlas:
- **Despliegue gradual de Microsoft (CFR).** [Windows Server queda fuera](https://www.microsoft.com/en-us/windows-server/blog/2026/02/23/prepare-your-servers-for-secure-boot-certificate-updates/). Por eso Microsoft pide a los administradores que inicien el cambio a mano en los servidores que no salieron de fábrica con los certificados nuevos.
- **Parches mensuales.** Los de Windows Server 2025, [como el de octubre](https://support.microsoft.com/en-us/servicing/os/windows-server/2026/10/kb5126646-windows-server-2025-security-update), sí amplían la entrega automática, pero solo a equipos que Microsoft considera de «alta confianza».
Es decir: algunos servidores ya estarán hechos y otros no. Hay que medirlo.

## Por qué el registro no basta {#registry | El registro engaña}
La comprobación habitual es leer `UEFICA2023Status` y esperar `Updated`. La probamos en dos máquinas públicas de GitHub, las dos con Secure Boot **apagado** y con los mismos cuatro certificados en KEK y DB:
| | Windows Server 2022 | Windows Server 2025 |
|---|---|---|
| Secure Boot | Apagado | Apagado |
| Certificados de 2023 en KEK y DB | Sí | Sí |
| `UEFICA2023Status` | `Updated` | `InProgress` |
| `UEFICA2023Error` | Ninguno | `0x80071149` |
El primer servidor parece terminado, pero Secure Boot no lo está protegiendo. El segundo parece averiado, pero ese código solo significa «Secure Boot no está activado en esta máquina». No sabemos por qué cada uno acabó en un estado distinto.

## Comprueba tus servidores {#check | Comprobarlo}
El script solo lee. Mira si Secure Boot está encendido, extrae los certificados del firmware, traduce el error y muestra el último evento. [Descargar Get-SecureBootCertStatus.ps1](/assets/resources/Get-SecureBootCertStatus.ps1)
```
# Windows PowerShell 5.1, como administrador
.\Get-SecureBootCertStatus.ps1

# Varios servidores a la vez, con el resultado en un archivo
Invoke-Command -ComputerName (Get-Content .\servers.txt) -FilePath .\Get-SecureBootCertStatus.ps1 |
  Export-Csv .\secure-boot.csv -NoTypeInformation -Encoding UTF8
```
Resultado real en Windows Server 2025, sin el nombre del equipo ni los campos vacíos:
```
System           : Windows Server 2025 Datacenter
Verdict          : Not applicable: Secure Boot is off
SecureBoot       : Off
Status           : InProgress
BootManager2023  : False
Error            : 0x80071149 Secure Boot is not enabled on this machine
AvailableUpdates : 0x8402
Task             : Disabled
```
| `Verdict` | Qué significa | Qué hacer |
|---|---|---|
| `Done` | Certificados puestos y Windows lo confirma | Nada |
| `Pending` | Faltan certificados; mira `Missing` | Iniciar el cambio |
| `In progress` | Empezado y sin errores | Esperar a la tarea o reiniciar |
| `Almost` | Falta el gestor de arranque nuevo | Reiniciar y volver a mirar |
| `Blocked` | Hay un error | Ver la tabla de eventos |
| `Check` | Certificados presentes, pero Windows no informa | Confirmar con el fabricante |
| `Not applicable` | Arranque BIOS o Secure Boot apagado | Decidir si debe seguir así |

## Inicia el cambio {#update | Actualizar}
> **Esto sí modifica el firmware** Empieza por servidores de prueba. Instala antes los parches de Windows y el firmware del fabricante, y ten a mano la clave de recuperación de BitLocker. En las páginas de Microsoft que hemos leído no hay un procedimiento para deshacerlo.
Es [el procedimiento de Microsoft](https://support.microsoft.com/en-us/servicing/os/secure-boot/2025/09/registry-key-updates-for-secure-boot-windows-devices-with-it-managed-updates), y necesita Secure Boot encendido:
```
reg add HKLM\SYSTEM\CurrentControlSet\Control\SecureBoot /v AvailableUpdates /t REG_DWORD /d 0x5944 /f
Start-ScheduledTask -TaskName "\Microsoft\Windows\PI\Secure-Boot-Update"
```
1. Espera a que `AvailableUpdates` baje a `0x4100`: los certificados ya están y falta el gestor de arranque.
2. Reinicia el servidor y lanza otra vez la tarea.
3. El valor final es `0x4000`. Pasa el script: debe decir `Done`, y el registro del sistema debe tener el evento 1808.
Si no lanzas la tarea a mano, se ejecuta al arrancar y cada 12 horas. Para muchos servidores hay [una directiva de grupo](https://support.microsoft.com/en-us/servicing/os/secure-boot/2025/09/group-policy-objects-gpo-method-of-secure-boot-for-windows-devices-with-it-managed-updates). Usa un solo método por servidor.

## Si se atasca {#events | Si se atasca}
Los eventos están en el registro del sistema, casi todos con origen TPM-WMI:
| Evento | Significado | Qué hacer |
|---|---|---|
| 1032 | Choca con la configuración de BitLocker | Suspenderlo durante dos reinicios y reactivarlo |
| 1795 | El firmware rechazó el cambio | Actualizar el firmware. En Hyper-V, ver abajo |
| 1796 | Error inesperado; el mensaje dice cuál | Leer el código. Windows reintenta al reiniciar |
| 1800 | Hace falta reiniciar | Reiniciar |
| 1802 | Fallo de firmware conocido | Preguntar al fabricante |
| 1803 | Falta una clave KEK firmada por el fabricante | Preguntar al fabricante. En Hyper-V, parchear la máquina virtual |
| 1808 | Terminado | Nada |
- **Hyper-V:** el evento 1795 con «The media is write protected» era [un fallo conocido](https://support.microsoft.com/en-us/servicing/os/secure-boot/2026/03/known-issues-and-resolutions-for-secure-boot-certificates-updates). Se corrige con los parches de marzo de 2026, o de abril en Windows Server 2025, instalados **en el anfitrión y en la máquina virtual**.
- **VMware:** sigue [el artículo 423893 de Broadcom](https://knowledge.broadcom.com/external/article?articleNumber=423893). No hemos podido leerlo entero ni probarlo.
- **Restablecer el firmware:** si vuelve a unos valores de fábrica sin el certificado de 2023, [el servidor puede no arrancar](https://support.microsoft.com/en-us/servicing/os/secure-boot/2025/09/frequently-asked-questions-about-the-secure-boot-update-process) y hace falta un USB de recuperación. Apúntalo en [el plan de recuperación](/es/analisis/plan-recuperacion-despues-de-migrar/).

> **¿Tienes muchos servidores?** La [Revisión 2027](/es/revision-2027/) (49 €) los mira todos, ordena lo que caduca y comprueba el plan que escriba tu IA.

## Fuentes y límites {#sources | Fuentes}
- [Microsoft — Caducidad de los certificados de Secure Boot](https://support.microsoft.com/en-us/servicing/os/secure-boot/2025/06/windows-secure-boot-certificate-expiration-and-ca-updates): fechas y sustitutos.
- [Microsoft — Guía de solución de problemas](https://support.microsoft.com/en-us/servicing/os/secure-boot/2026/03/secure-boot-troubleshooting-guide): orden de los pasos y valores de `AvailableUpdates`.
- [Microsoft — Eventos de actualización de DB y DBX](https://support.microsoft.com/en-us/topic/secure-boot-db-and-dbx-variable-update-events-37e47cf8-608b-4a87-8175-bdead630eb69): significado de cada evento.
- [Microsoft — Prepara tus servidores](https://www.microsoft.com/en-us/windows-server/blog/2026/02/23/prepare-your-servers-for-secure-boot-certificate-updates/): por qué Windows Server es distinto.
- [Código y pruebas en GitHub](https://github.com/raycbn/consola-abierta/tree/main/labs/secure-boot): el laboratorio se puede repetir.
Revisión: 29 de diciembre de 2026. No hemos probado el cambio completo en un servidor con Secure Boot encendido, ni el script en Windows Server 2012, 2016 o 2019 ni en hardware físico.
