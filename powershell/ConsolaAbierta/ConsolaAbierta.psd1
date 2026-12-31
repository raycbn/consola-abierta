@{
    RootModule        = 'ConsolaAbierta.psm1'
    ModuleVersion     = '1.1.1'
    GUID              = 'b0f7f7c1-5d2e-4a0e-9a53-3a6f2f1c8e47'
    Author            = 'Ray Vega'
    CompanyName       = 'Consola Abierta'
    Copyright         = '(c) Ray Vega. MIT licence.'
    Description       = 'Read-only commands that say which security fixes a Windows Server, Windows 11 or Windows 10 computer lacks, which are being exploited (CISA) and when each Microsoft product loses support. Data is downloaded from consolaabierta.com; nothing about your servers is sent. / Comandos de solo lectura: parches que faltan, fallos explotados y fin de soporte.'
    PowerShellVersion = '5.1'
    CompatiblePSEditions = @('Desktop', 'Core')
    FunctionsToExport = @('Get-CABuild', 'Test-CAPatchLevel', 'Get-CASupportDate', 'Get-CADeadline')
    CmdletsToExport   = @()
    VariablesToExport = @()
    AliasesToExport   = @()
    PrivateData       = @{
        PSData = @{
            Tags         = @('WindowsServer', 'Patching', 'Security', 'EndOfSupport', 'CISA', 'KEV', 'SQLServer', 'Windows', 'Windows11', 'Windows10', 'PSEdition_Desktop', 'PSEdition_Core')
            LicenseUri   = 'https://github.com/raycbn/consola-abierta/blob/main/powershell/LICENSE'
            ProjectUri   = 'https://consolaabierta.com/en/open-data/'
            ReleaseNotes = 'Same commands and same output. The code now follows one style, checked on every change.'
        }
    }
}
