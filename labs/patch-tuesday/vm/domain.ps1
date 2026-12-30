$ProgressPreference = 'SilentlyContinue'; $ErrorActionPreference = 'Stop'; $WarningPreference = 'SilentlyContinue'
net user Administrator '@@PASS@@' | Out-Null
Import-Module ADDSDeployment
Install-ADDSForest -DomainName lab.test -DomainNetbiosName LAB -InstallDns -SafeModeAdministratorPassword (ConvertTo-SecureString '@@PASS@@' -AsPlainText -Force) -NoRebootOnCompletion -Force | Format-List Status, Message | Out-String
exit 3010
