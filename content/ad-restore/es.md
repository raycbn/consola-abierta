slug: probar-restauracion-active-directory
title: Probar que Active Directory se puede restaurar
h1: Tienes copia de Active Directory. ¿Has probado a restaurarla?
description: Cómo saber si la copia de tu dominio sirve: fecha, caducidad y un ensayo aislado con cinco comprobaciones y tiempos medidos. Solo lectura en producción.
deck: Una copia sin ensayo es una suposición. El ensayo se hace en una red aislada, no toca producción y te deja el dato que nadie tiene: cuánto se tarda.
crumb: Restaurar Active Directory
labels: Resilience & Recovery · Systems & Infrastructure
topics: resilience-recovery systems-infrastructure it-operations
read: 5 min
date: 2026-12-30
summary: Qué mirar hoy en tus copias, cómo montar el ensayo sin peligro y las cinco comprobaciones que lo dan por bueno.
status: Método ensayado en un dominio Samba · sin probar con controladores de Microsoft
aside: Producto = Active Directory Domain Services | Caducidad = La vida de los objetos eliminados de tu bosque | Audiencia = Administración de sistemas · Continuidad | Riesgo principal = Descubrir el fallo el día que hace falta | Validación = Parcial, detallada en el texto
next: El plan entero | Revisa el plan que escribe tu IA | /es/analisis/revisar-plan-recuperacion-ia/ | Un script que comprueba orden, tiempos y huecos. || Diseñar la prueba | Medir la recuperación | /es/analisis/disenar-prueba-disaster-recovery-medir-recuperacion-servicio/ | Alcance, RTO y evidencias. || Las cuentas | Cuentas de servicio olvidadas | /es/analisis/cuentas-servicio-olvidadas/ | Lo que se romperá al restaurar sin saberlo.
---
> **En resumen** Mira hoy la fecha de la última copia y cuánto vale. Después restaura un controlador en una red sin salida, comprueba cinco cosas y apunta el tiempo. Repítelo cada seis meses o [cuando cambies de versión](/es/analisis/plan-recuperacion-despues-de-migrar/).

## Hoy, en cinco minutos {#today | Hoy}
Solo lee. En un controlador de dominio, como administrador:
```
# Última copia de cada partición, según el propio directorio
repadmin /showbackup *

# Cuántos días sirve una copia (vacío: valor por defecto)
$path = "CN=Directory Service,CN=Windows NT,CN=Services,$((Get-ADRootDSE).configurationNamingContext)"
(Get-ADObject $path -Properties tombstoneLifetime).tombstoneLifetime
```
| Pregunta | Si la respuesta es mala |
|---|---|
| ¿La fecha es de esta semana? | La copia falla o no incluye el estado del sistema |
| ¿Es más antigua que ese número de días? | [Ya no sirve para restaurar](https://support.microsoft.com/kb/216993). Lo normal son 180 días, pero lee el tuyo |
| ¿Hay copia de dos controladores, en sitios distintos? | Un solo fallo os deja sin directorio |
| ¿Hay una copia que no se pueda borrar desde el dominio? | Quien entre como administrador borrará también las copias |
| ¿Sabes la contraseña del modo de restauración (DSRM)? | Sin ella no se entra. Guárdala fuera del dominio |

## Qué copia vale {#backup | La copia}
Microsoft pide el [estado del sistema](https://learn.microsoft.com/en-us/windows-server/identity/ad-ds/manage/forest-recovery-guide/ad-forest-recovery-backing-up-system-state), con Copias de seguridad de Windows Server o con esta orden:
```
wbadmin start systemstatebackup -backuptarget:E:
```
Una instantánea de la máquina virtual es cómoda, pero no la uses como única copia.

## Monta el ensayo sin peligro {#rehearsal | El ensayo}
> **Nunca en la red de producción** Un controlador restaurado se cree el de verdad. Si ve a los otros, puede replicar cambios antiguos. Usa una red virtual interna, sin salida, y comprueba el aislamiento antes de encenderlo.
1. Crea la red aislada y una máquina con la misma versión de Windows Server.
2. Pon en marcha el cronómetro.
3. Restaura el estado del sistema en modo DSRM.
4. Arranca con normalidad y pasa las cinco comprobaciones.
5. Para el cronómetro. Ese número va al plan.
6. Destruye la máquina: contiene las contraseñas de todo el dominio.

## Las cinco comprobaciones {#checks | Comprobaciones}
| Qué | Cómo |
|---|---|
| El dominio responde | `dcdiag /test:sysvolcheck /test:advertising` |
| Están las personas | Cuenta usuarios y grupos y compáralo con el día de la copia |
| Los grupos conservan sus miembros | Elige tres grupos importantes y mira quién está |
| Alguien puede entrar | Une una máquina de prueba o inicia sesión con un usuario conocido |
| Están las directivas | Abre la carpeta SYSVOL y cuenta las directivas |
Anota también **qué se ha perdido**: todo lo que cambió después de la copia. Es el dato que hay que enseñar a quien decide cada cuánto se copia.

## Nuestro ensayo {#ours | Nuestro ensayo}
Creamos un dominio con Samba, hicimos copia, borramos una unidad organizativa con tres usuarios y restauramos en otro servidor:
```
after the accident: 0 of 3 users
users back: 3 of 3
group: ana marta
Checked 3795 objects (0 errors)
```
Un usuario creado después de la copia no volvió, como era de esperar. Sirve para ensayar el método. No demuestra nada sobre `wbadmin` ni sobre tus controladores.

## Lo que no hemos probado {#limits | Límites}
- La restauración con herramientas de Microsoft. Las órdenes de `repadmin`, `wbadmin` y `dcdiag` salen de su documentación.
- La recuperación de un bosque entero, que tiene [su propia guía](https://learn.microsoft.com/en-us/windows-server/identity/ad-ds/manage/forest-recovery-guide/ad-forest-recovery-guide) y más pasos.

## Fuentes {#sources | Fuentes}
Leídas el 30 de diciembre de 2026.
- [Microsoft: copia del estado del sistema](https://learn.microsoft.com/en-us/windows-server/identity/ad-ds/manage/forest-recovery-guide/ad-forest-recovery-backing-up-system-state): qué incluir y con qué orden.
- [Microsoft: vida útil de una copia de Active Directory](https://support.microsoft.com/kb/216993): por qué caduca.
- [Consola Abierta: laboratorio](https://github.com/raycbn/consola-abierta/tree/main/labs/guides-ops): `ad-restore.sh`.
