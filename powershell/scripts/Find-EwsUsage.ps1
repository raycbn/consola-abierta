<#
.SYNOPSIS
    Finds programs, scripts and settings that still use Exchange Web Services (EWS).
.DESCRIPTION
    Read-only. Looks for Microsoft's EWS library in the program folders, and for the EWS address or
    permission inside the text files of the folders in -Path.
    Consola Abierta - https://consolaabierta.com
.PARAMETER Path
    Folders that hold your own programs and scripts.
.EXAMPLE
    .\Find-EwsUsage.ps1 -Path D:\Apps, E:\Scripts
#>
[CmdletBinding()]
param(
    [string[]]$Path = @("$env:SystemDrive\inetpub", "$env:SystemDrive\Scripts")
)

$ewsPattern = 'EWS/Exchange\.asmx|Microsoft\.Exchange\.WebServices|full_access_as_app'
$textFiles = '*.config', '*.ps1', '*.psm1', '*.json', '*.xml', '*.ini', '*.vbs'
$maximumSize = 5MB

$ownFolders = @($Path | Where-Object { Test-Path -LiteralPath $_ })
$programFolders = @($env:ProgramFiles, ${env:ProgramFiles(x86)} | Where-Object { $_ -and (Test-Path -LiteralPath $_) })

$libraries = foreach ($folder in $ownFolders + $programFolders | Select-Object -Unique) {
    Get-ChildItem -LiteralPath $folder -Recurse -File -Filter 'Microsoft.Exchange.WebServices*.dll' -ErrorAction SilentlyContinue
}

$references = foreach ($folder in $ownFolders) {
    Get-ChildItem -Path $folder -Recurse -File -Include $textFiles -ErrorAction SilentlyContinue |
        Where-Object Length -LT $maximumSize |
        Where-Object { Select-String -LiteralPath $_.FullName -Pattern $ewsPattern -Quiet -ErrorAction SilentlyContinue }
}

@($libraries) + @($references) | Where-Object { $_ } | Select-Object -Property FullName, LastWriteTime
