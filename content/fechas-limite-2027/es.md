slug: fechas-limite-microsoft-2027
title: Fechas límite de Microsoft en 2027
h1: Fechas límite de Microsoft en 2027 para quien administra servidores
description: Calendario 2027 para administradores: fin de Windows Server 2016 y SQL Server 2017, Entra Connect, EWS, firma NTLM y certificados de Windows Update.
deck: Siete fechas que rompen algo si no haces nada. Ordenadas, con lo que falla, cómo comprobarlo y un archivo para llevarlas a tu agenda.
crumb: Fechas límite 2027
labels: Systems & Infrastructure · IT Operations
topics: systems-infrastructure it-operations
read: 4 min
date: 2026-12-29
summary: Calendario con lo que deja de funcionar, a quién afecta y qué comprobar primero, con archivo para el calendario.
status: Fechas contrastadas con páginas de Microsoft el 29 de diciembre de 2026
aside: Alcance = Servidores Windows y servicios conectados | Primera fecha = 12 de enero de 2027 | Audiencia = Administración de sistemas · Responsables de TI | Riesgo principal = Enterarse cuando ya ha fallado | Validación = Fechas contrastadas con Microsoft
next: Empieza por aquí | Windows Server 2016 sin soporte | /es/analisis/fin-soporte-windows-server-2016/ | Cuatro salidas y calculadora de coste de ESU. || Mirando más lejos | Qué desaparece en Windows Server 2028 | /es/analisis/windows-server-2028-funciones-eliminadas/ | Un script te dice qué usas hoy. || Referencia | Versiones y fin de soporte | /es/versiones/ | Fechas de Windows Server, SQL Server, PowerShell y .NET.
---
> **En resumen** La primera fecha es el 12 de enero, con el fin de Windows Server 2016. Entre abril y junio se juntan cinco cambios que paran cosas de verdad: sincronización de identidades, integraciones de correo, clientes NTLM y Windows Update. Apunta las siete y asigna un responsable a cada una.

## El calendario {#calendar | Calendario}
| Fecha | Qué ocurre | Te afecta si | Qué hacer |
|---|---|---|---|
| 12 de enero | Fin del soporte de Windows Server 2016 | Tienes servidores con 2016 | [Decidir servidor a servidor](/es/analisis/fin-soporte-windows-server-2016/) |
| 1 de abril | EWS se apaga en Exchange Online | Alguna aplicación lee buzones o calendarios por EWS | [Pasar a Microsoft Graph](https://techcommunity.microsoft.com/blog/exchange/exchange-online-ews-your-time-is-almost-up/4492361) |
| 7 de abril | Entra Connect Sync deja de sincronizar si no cumple | Sincronizas Active Directory con la nube | [Dos condiciones que revisar](/es/analisis/entra-connect-sync-abril-2027/) |
| Mayo, sin día | Windows Server exige firma NTLM | Algo que no es Windows se autentica con NTLM | [Buscar clientes sin firma](/es/analisis/firma-ntlm-obligatoria-mayo-2027/) |
| 17 de mayo | Caducan certificados de Windows Update en 2016 y 2019 | Se actualizan sin WSUS y van atrasados | [Comprobar el parche mínimo](/es/analisis/certificados-windows-update-2027/) |
| 19 de junio | Lo mismo en 2022 y 2025 | Igual | [Comprobar el parche mínimo](/es/analisis/certificados-windows-update-2027/) |
| 12 de octubre | Fin del soporte de SQL Server 2017 | Tienes instancias de SQL Server 2017 | [Ver la ficha oficial](https://learn.microsoft.com/en-us/lifecycle/products/sql-server-2017) |
[Descargar las fechas para tu calendario (.ics)](/assets/resources/fechas-limite-microsoft-2027.ics). Funciona en Outlook, Google Calendar y Apple. Cada fecha avisa 30 días antes.

## Otros productos que terminan en 2027 {#others | Otros productos}
No cortan nada ese día: dejan de recibir parches.
| Fecha | Fin de soporte |
|---|---|
| 11 de enero | System Center 2016, BizTalk Server 2016 y Team Foundation Server 2017 |
| 12 de enero | Windows 10 Enterprise LTSC 2021 y .NET Framework 4.6.2 |
| 13 de abril | Visual Studio 2017 |
| 12 de julio | Parches de pago (ESU) de SQL Server 2014 |
| 12 de octubre | Windows 11 24H2 Enterprise y Education, y Windows 11 25H2 Home y Pro |
La edición IoT Enterprise de LTSC 2021 sigue con soporte hasta 2032. Todas las fechas están en [la lista de 2027 de Microsoft](https://learn.microsoft.com/en-us/lifecycle/end-of-support/end-of-support-2027) y en [la información de versiones de Windows 11](https://learn.microsoft.com/en-us/windows/release-health/windows11-release-information).

## Lo que ya venció en 2026 {#past | Ya vencido}
Si alguna de estas sigue pendiente, va antes que todo el calendario:
- **PowerShell 7.4 y 7.5** se quedaron sin soporte el 10 de noviembre. El destino es [la 7.6 LTS](/es/analisis/powershell-7-6-migracion-empresarial/).
- **SQL Server 2016** terminó su soporte extendido el 14 de julio.
- **Certificados de arranque seguro.** Los de 2011 empezaron a caducar en junio de 2026. En Windows Server [no des por hecho que se renuevan solos](/es/analisis/certificados-secure-boot-windows-server/): Microsoft pide que lo inicie un administrador.
Para mirar el último en cada servidor:
```
# Solo lectura. "Updated" es el valor esperado, pero no basta.
Confirm-SecureBootUEFI
Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\SecureBoot\Servicing' -ErrorAction SilentlyContinue |
  Select-Object UEFICA2023Status, UEFICA2023Error
```
La primera línea tiene que devolver `True`. En dos máquinas públicas de GitHub con Secure Boot apagado, el registro dijo `Updated` en una e `InProgress` en la otra. Usa [el script que lee los certificados del firmware](/es/analisis/certificados-secure-boot-windows-server/).

## En qué orden atacarlo {#order | Orden}
1. **Esta semana:** cuenta cuántos servidores 2016 y cuántas instancias de SQL Server 2017 tienes.
2. **En enero:** mira la versión y la autenticación de Entra Connect. Son diez minutos y evita la avería más visible.
3. **También en enero:** amplía el registro de NTLM. Necesitas al menos un mes de datos antes de mayo.
4. **En febrero:** pregunta a cada proveedor que toque el correo si usa EWS y qué día cambia.
5. **En marzo:** saca la lista de servidores sin el parche de julio de 2026.
> **Prueba también la recuperación** Un plan de recuperación escrito en 2026 describe servidores, cuentas y conexiones que estas fechas van a cambiar. Revisa [qué tocar en el plan después de migrar](/es/analisis/plan-recuperacion-despues-de-migrar/).

## Lo que no está aquí {#scope | Qué no está}
Esta lista cubre servidores Windows y lo que se conecta a ellos. No incluye cambios de Teams, SharePoint, Azure ni licencias. Tampoco fechas que Microsoft no ha confirmado: la retirada de WSUS, por ejemplo, llega con Windows Server 2028 y no tiene día.

> **Comprueba tu lista ahora** Pega tus versiones en el [comprobador gratuito](/es/comprobador-versiones/) y verás cuáles te afectan.

> **¿Tienes muchos servidores?** La [Revisión 2027](/es/revision-2027/) (49 €) los mira todos, ordena lo que caduca y comprueba el plan que escriba tu IA.

## Fuentes y límites {#sources | Fuentes}
- [Microsoft — Ciclo de vida de Windows Server 2016](https://learn.microsoft.com/en-us/lifecycle/products/windows-server-2016): 12 de enero de 2027.
- [Microsoft — Retirada de EWS en Exchange Online](https://techcommunity.microsoft.com/blog/exchange/exchange-online-ews-your-time-is-almost-up/4492361): 1 de abril de 2027. Exchange en servidores propios no cambia.
- [Microsoft — Actualizar Entra Connect Sync](https://learn.microsoft.com/en-us/entra/identity/hybrid/connect/how-to-upgrade-previous-version): 7 de abril de 2027.
- [Microsoft — Firma NTLM](https://support.microsoft.com/help/5135557): fases de noviembre de 2026 y mayo de 2027.
- [Microsoft — Certificados de Windows Update](https://techcommunity.microsoft.com/blog/windows-itpro-blog/prepare-for-windows-update-certificate-rotation-in-2027/4562463): 17 de mayo y 19 de junio de 2027.
- [Microsoft — Ciclo de vida de SQL Server 2017](https://learn.microsoft.com/en-us/lifecycle/products/sql-server-2017): 12 de octubre de 2027.
Revisión: 29 de diciembre de 2026. Corrección del mismo día: el error de Windows Server 2025 que citábamos solo indicaba que Secure Boot estaba apagado. Microsoft puede mover fechas: confirma la fuente antes de planificar.
