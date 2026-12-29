slug: firma-ntlm-obligatoria-mayo-2027
title: Firma NTLM obligatoria en mayo de 2027
h1: Windows Server exigirá firma NTLM en mayo de 2027: cómo saber qué dejará de entrar
description: En mayo de 2027 Windows Server rechazará clientes NTLM sin firma. Script de solo lectura, probado en 2022 y 2025, para encontrarlos y plan de cambio.
deck: Tus servidores ya anotan cada conexión que fallará. El problema es que el registro la muestra igual que las correctas y guarda muy poco historial.
crumb: Firma NTLM
labels: Systems & Infrastructure · Security
topics: systems-infrastructure it-operations automation-engineering
read: 6 min
date: 2026-12-29
summary: Qué cambia en mayo de 2027, un script probado que lista los clientes sin firma y cómo activar la exigencia sin sustos.
status: Script probado en Windows Server 2022 y 2025 · resto contrastado con documentación oficial
aside: Producto = Windows Server 2016 a 2025 | Fecha límite = Mayo de 2027, sin día concreto | Audiencia = Administración de sistemas · Seguridad | Riesgo principal = Automatizaciones y equipos antiguos que no firman | Validación = Script probado en laboratorio público
next: También en 2027 | Todas las fechas límite de Microsoft | /es/analisis/fechas-limite-microsoft-2027/ | Calendario para servidores, con archivo para tu agenda. || Siguiente versión | Qué desaparece en Windows Server 2028 | /es/analisis/windows-server-2028-funciones-eliminadas/ | Un script te dice qué usas hoy de esa lista. || Antes de cambiar | Lista de comprobación de DR | /es/recursos/lista-comprobacion-dr/ | Para que un cambio de seguridad no rompa la recuperación.
---
> **En resumen** Desde el 10 de noviembre de 2026 los clientes Windows actualizados ofrecen firma NTLM. En mayo de 2027 serán los servidores los que la exijan, y rechazarán a quien no la ofrezca. Busca hoy esos clientes con el script de esta página, arréglalos y activa la exigencia servidor a servidor antes de que lo haga Microsoft.

## Qué cambia y cuándo {#change | Qué cambia}
Microsoft responde así a la vulnerabilidad CVE-2026-118737, y lo hace [en dos fases](https://support.microsoft.com/help/5135557):
| Fase | Fecha | Clientes | Servidores |
|---|---|---|---|
| 1 | 10 de noviembre de 2026 | Los Windows actualizados ofrecen firma en todas las conexiones no anónimas | Aceptan clientes con y sin firma |
| 2 | Mayo de 2027 | Igual | Exigen firma. El cliente que no la ofrece queda fuera |
Microsoft no da el día exacto de mayo. Afecta a Windows Server 2016, 2019, 2022 y 2025. Las conexiones anónimas y de invitado quedan exentas, y Kerberos no cambia.
Un Windows al día no debería darte problemas. Los darán las otras cosas que se autentican con NTLM: escáneres que guardan en una carpeta, cabinas de disco, proxies, aplicaciones antiguas y herramientas de automatización.

## Encuentra los clientes que no firman {#find | Encontrarlos}
Windows Server 2019 y posteriores anotan cada autenticación en el registro `Microsoft-Windows-NTLM/Operational`, con los eventos 4022 y 4023. Hay una trampa: las conexiones buenas y las malas pueden aparecer con el mismo nivel. Hay que mirar los bits de la conexión, no el icono de aviso.
Este script lo hace por ti. Solo lee, no envía nada y agrupa por cliente. [Descargar Get-UnsignedNtlmClient.ps1](/assets/resources/Get-UnsignedNtlmClient.ps1)
```
# En cada servidor, como administrador
.\Get-UnsignedNtlmClient.ps1 -Days 30 | Format-Table -AutoSize

# Con los clientes que ya firman, a un archivo
.\Get-UnsignedNtlmClient.ps1 -Days 30 -All | Export-Csv .\ntlm.csv -NoTypeInformation -Encoding UTF8
```
Lee los campos del evento y no su texto, así que no depende del idioma del servidor. El archivo contiene usuarios y direcciones IP: guárdalo como información sensible.

## Lo que vimos al probarlo {#lab | Lo que vimos}
Lo ejecutamos el 29 de diciembre de 2026 en Windows Server 2022 (20348.6019) y 2025 (26100.34034), en máquinas públicas de GitHub. Esas máquinas ya traían en el registro las conexiones de quien las preparó, y el resultado enseña más que un ejemplo inventado:
| Quién se conectó | Proceso | Indicadores | Firma |
|---|---|---|---|
| La herramienta que construyó la imagen, por WinRM | `svchost (WinRM)` | `0xa08a8205` | No |
| PowerShell remoto de Windows, por WinRM | `svchost (WinRM)` | `0xe2888235` | Sí |
| Un `net use` local | `SYSTEM` | `0xe2888215` | Sí |
Mismo servidor y mismo servicio, con resultados opuestos según el cliente. En Windows Server 2022, 268 de los eventos eran de clientes sin firma. **Si administras servidores por WinRM con una herramienta que no es de Windows y usa NTLM, revísala la primera.**
Activamos después la exigencia de firma en el servidor y el cliente que firmaba siguió entrando. No probamos qué ve un cliente rechazado, ni Windows Server 2016 y 2019, ni un dominio real.

## Dos límites del registro {#limits | Límites}
- **Guarda muy poco.** En las dos máquinas el registro ocupaba 1 MB como máximo, menos de 300 eventos. En un servidor de archivos con uso normal pueden ser minutos. El script avisa si el historial es más corto que lo que has pedido.
- **Windows Server 2016 no tiene estos eventos.** Sabe firmar, pero no te dirá quién no lo hace. Ese sistema además [pierde el soporte el 12 de enero](/es/analisis/fin-soporte-windows-server-2016/).
Para ampliar el registro a 64 MB, ejecuta esto en cada servidor. Es un cambio, así que pásalo por tu proceso habitual:
```
wevtutil sl Microsoft-Windows-NTLM/Operational /ms:67108864
```
Déjalo recoger datos al menos un mes completo, para incluir los trabajos de cierre y las copias mensuales.

## Qué hacer con cada cliente {#fix | Qué hacer}
1. **Mira si puede usar Kerberos.** Es la salida buena. Muchas veces basta con conectar por el nombre del servidor y no por su dirección IP.
2. **Actualiza el programa o el equipo.** Pregunta al fabricante por la compatibilidad con la firma NTLM.
3. **Cambia el método.** Una automatización por WinRM puede usar Kerberos o certificado.
4. **Si no hay arreglo, sepáralo.** Llévalo a un servidor con un responsable y una fecha de retirada.
Microsoft reconoce además [un fallo conocido](https://support.microsoft.com/help/5135557): tras la actualización de noviembre, algunos proxies de autenticación y sistemas de inicio de sesión único fallan porque no implementan bien NTLM. Para eso existe `ClientAllowUnsignedNtlm`, en el cliente. Es un parche temporal, no una solución.

## Activa la exigencia antes que Microsoft {#enforce | Activarla}
Cuando un servidor lleve un mes sin clientes sin firma, actívala tú. Así eliges el día y el orden:
```
# Exigir firma. No hace falta reiniciar.
$ruta = 'HKLM:\SYSTEM\CurrentControlSet\Control\Lsa\MSV1_0'
Set-ItemProperty $ruta -Name ServerRequireNtlmSign -Value 1 -Type DWord

# Volver atrás
Set-ItemProperty $ruta -Name ServerRequireNtlmSign -Value 0 -Type DWord
```
Empieza por un servidor poco crítico. Un cliente rechazado recibe el error `0x80090302`, y el servidor lo anota en el evento 4023. No cuentes con volver atrás para siempre: Microsoft avisa de que podría retirar estos valores.
> **No olvides el entorno de recuperación** Los servidores de la réplica y las cuentas de los trabajos de copia también se autentican. Comprueba que funcionan con la firma exigida antes de necesitarlos.

> **¿Tienes muchos servidores?** La [Revisión 2027](/es/revision-2027/) (49 €) los mira todos, ordena lo que caduca y comprueba el plan que escriba tu IA.

## Fuentes y límites {#sources | Fuentes}
- [Microsoft — Mejoras de seguridad en la firma NTLM](https://support.microsoft.com/help/5135557): fases, eventos, valores del registro y fallo conocido.
- [Código y pruebas en GitHub](https://github.com/raycbn/consola-abierta/tree/main/labs/ws2028): el laboratorio se puede repetir.
Revisión: 29 de diciembre de 2026. Script probado en Windows Server 2022 y 2025. El cambio del tamaño del registro no se ejecutó en el laboratorio.
