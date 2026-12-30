slug: migrar-servidor-archivos
title: Migrar un servidor de archivos con robocopy
h1: Migra un servidor de archivos sin perder permisos: dos copias y una comprobación
description: Migrar un servidor de archivos Windows con robocopy, en dos pasadas, y un script que compara archivos, permisos y recursos compartidos. Probado.
deck: Que robocopy termine no quiere decir que esté todo. En nuestra prueba, un archivo abierto se quedó fuera y solo lo dijo un número.
crumb: Migrar archivos
labels: Systems & Infrastructure · IT Operations
topics: systems-infrastructure it-operations
read: 5 min
date: 2026-12-30
summary: La primera copia con la gente trabajando, la segunda en la ventana y un script que demuestra que son iguales.
status: Copia, comparación y recursos compartidos probados en Windows Server 2022 y 2025, en un solo servidor
aside: Vale para = Windows Server 2016 y posteriores como origen | Herramienta = robocopy, incluida en Windows | Audiencia = Administración de sistemas | Riesgo principal = Permisos y archivos abiertos | Validación = Parcial, detallada en el texto
next: Si vienes de 2016 | Qué hacer con cada servidor | /es/analisis/fin-soporte-windows-server-2016/ | Cuándo migrar y cuándo actualizar. || Antes de apagar el viejo | ¿Quién usa SMBv1? | /es/analisis/auditar-smb1-windows-server/ | Escáneres y equipos que no verán el nuevo. || El otro papel de ese servidor | Migrar DHCP | /es/analisis/migrar-dhcp-windows-server-2025/ | Con el error que da Windows Server 2025.
---
> **En resumen** Copia una vez con la gente trabajando. En la ventana, corta el acceso, copia otra vez y pasa la comparación. No apagues el servidor viejo hasta que salga vacía.

## Antes: decide y apunta {#before | Antes}
- **¿Muchos servidores o muchos permisos locales?** Mira [Storage Migration Service](https://learn.microsoft.com/en-us/windows-server/storage/storage-migration-service/overview), de Microsoft, que también traspasa el nombre y la dirección. Lo de esta página es para uno o dos servidores.
- **Permisos de grupos locales.** Un permiso dado a `SERVIDOR\Ventas` no significa nada en otra máquina. Cámbialo antes por un grupo del dominio.
- **Rutas escritas en otros sitios.** Accesos directos, macros, copias de seguridad y escáneres apuntan al nombre viejo. Algunos escáneres, además, [solo hablan SMBv1](/es/analisis/auditar-smb1-windows-server/).

## Primera copia, con la gente trabajando {#first | Primera copia}
En el servidor nuevo, como administrador:
```
# Copia. /MIR borra en el destino lo que no esté en el origen: revisa las dos rutas.
robocopy \\VIEJO\D$\Datos D:\Datos /MIR /COPY:DATSO /DCOPY:DAT /R:1 /W:1 /MT:16 /NP /LOG:C:\copia1.log
```
`DATSO` copia datos, atributos, fechas, permisos y propietario. Al terminar, mira el código con `$LASTEXITCODE`:
| Código | Qué quiere decir |
|---|---|
| 0 a 7 | Sin errores. El 0 es que no había nada nuevo |
| 8 o más | [Al menos un archivo no se copió](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/robocopy). Búscalo en el registro |
En la prueba dejamos un archivo abierto a propósito. Dio un 9, y solo faltaba ese.

## La ventana {#window | La ventana}
1. Avisa y cierra el acceso: quita los recursos compartidos del servidor viejo o déjalos en solo lectura.
2. Mira quién sigue dentro: `Get-SmbOpenFile | Select-Object ClientUserName, Path`.
3. Repite la misma orden con otro registro. Solo copia lo que ha cambiado.
4. Compara. Crea los recursos. Prueba con un usuario normal, no con el administrador.

## Demuestra que son iguales {#compare | La comparación}
Solo lee. Compara existencia, tamaño, fecha y permisos; con `-Hash`, también el contenido, y tarda mucho más.
```
# Read-only / Solo lectura. Compares two folder trees after a copy: missing files, sizes, dates and permissions.
param([Parameter(Mandatory)][string]$Source, [Parameter(Mandatory)][string]$Destination, [switch]$Permissions, [switch]$Hash)
function Get-Tree($root) {
  $root = (Resolve-Path -LiteralPath $root).ProviderPath.TrimEnd('\'); $map = @{}
  Get-ChildItem -LiteralPath $root -Recurse -Force -ErrorAction SilentlyContinue -ErrorVariable script:denied | ForEach-Object { $map[$_.FullName.Substring($root.Length)] = $_ }
  foreach ($e in $script:denied) { Write-Warning "Not read: $($e.TargetObject)" }
  $map
}
$a = Get-Tree $Source; $b = Get-Tree $Destination
foreach ($path in ($a.Keys + $b.Keys | Sort-Object -Unique)) {
  $x = $a[$path]; $y = $b[$path]
  $why = if (-not $y) { 'Missing in destination' } elseif (-not $x) { 'Only in destination' } elseif (-not $x.PSIsContainer) {
    if ($x.Length -ne $y.Length) { 'Size' } elseif ([math]::Abs(($x.LastWriteTimeUtc - $y.LastWriteTimeUtc).TotalSeconds) -gt 2) { 'Date' } elseif ($Hash -and (Get-FileHash -LiteralPath $x.FullName).Hash -ne (Get-FileHash -LiteralPath $y.FullName).Hash) { 'Content' }
  }
  if (-not $why -and $Permissions -and (Get-Acl -LiteralPath $x.FullName).Sddl -ne (Get-Acl -LiteralPath $y.FullName).Sddl) { $why = 'Permissions' }
  if ($why) { [pscustomobject]@{ Problem = $why; Path = $path; SourceSize = $x.Length; DestinationSize = $y.Length } }
}
```
```
.\file-compare.ps1 -Source \\VIEJO\D$\Datos -Destination D:\Datos -Permissions |
  Export-Csv .\diferencias.csv -NoTypeInformation -Encoding UTF8
```
Después de la segunda copia dio cero diferencias. Cambiamos un permiso en un solo archivo y lo encontró.

## Los recursos compartidos {#shares | Recursos}
robocopy no los copia. Guárdalos en el viejo y créalos en el nuevo, cambiando la ruta:
```
# En el servidor viejo. Solo lee.
Get-SmbShare -Special $false | ForEach-Object {
  [pscustomobject]@{ Name = $_.Name; Path = $_.Path; Description = $_.Description; Mode = "$($_.FolderEnumerationMode)"
    Access = @(Get-SmbShareAccess $_.Name | Select-Object AccountName, @{ n = 'Right'; e = { "$($_.AccessRight)" } }, @{ n = 'Type'; e = { "$($_.AccessControlType)" } }) }
} | Export-Clixml C:\recursos.xml
```
```
# En el nuevo. Crea los recursos.
foreach ($s in Import-Clixml C:\recursos.xml) {
  $p = @{ Name = $s.Name; Path = $s.Path.Replace('E:\Datos', 'D:\Datos'); FolderEnumerationMode = $s.Mode }
  if ($s.Description) { $p.Description = $s.Description }
  foreach ($r in 'Full', 'Change', 'Read') {
    $who = @($s.Access | Where-Object { $_.Right -eq $r -and $_.Type -eq 'Allow' }).AccountName
    if ($who) { $p["${r}Access"] = $who }
  }
  New-SmbShare @p
  $s.Access | Where-Object Type -eq 'Deny' | ForEach-Object { Block-SmbShareAccess $s.Name -AccountName $_.AccountName -Force }
}
```

## Si algo sale mal {#rollback | Volver atrás}
Vuelve a compartir en el servidor viejo. Por eso no se apaga: déjalo apartado y sin acceso al menos dos semanas. Lo que se haya guardado en el nuevo desde el cambio hay que traerlo a mano.

## Lo que no hemos probado {#limits | Límites}
- Una copia entre dos máquinas por la red. Probamos entre dos carpetas del mismo servidor, con 202 archivos, una ruta de 265 caracteres y permisos sin herencia.
- Desduplicación, cuotas, DFS, archivos cifrados ni millones de archivos.

## Fuentes {#sources | Fuentes}
Leídas el 30 de diciembre de 2026.
- [Microsoft: robocopy](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/robocopy): opciones y códigos de salida.
- [Microsoft: Storage Migration Service](https://learn.microsoft.com/en-us/windows-server/storage/storage-migration-service/overview): la alternativa para migraciones grandes.
- [Consola Abierta: laboratorio](https://github.com/raycbn/consola-abierta/tree/main/labs/guides-ops): `lab-files.ps1`.
