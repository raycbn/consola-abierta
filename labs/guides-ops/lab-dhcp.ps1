$ErrorActionPreference = 'Stop'; "### $((Get-CimInstance Win32_OperatingSystem).Caption)"
$r = Install-WindowsFeature DHCP -IncludeManagementTools; "install $($r.Success) restart $($r.RestartNeeded)"; Import-Module DhcpServer; Start-Service DHCPServer; Get-Service DHCPServer | Format-Table -AutoSize | Out-String
Add-DhcpServerv4Scope -Name Office -StartRange 10.50.0.10 -EndRange 10.50.0.200 -SubnetMask 255.255.255.0 -LeaseDuration 8.00:00:00
Set-DhcpServerv4OptionValue -ScopeId 10.50.0.0 -Router 10.50.0.1 -DnsServer 127.0.0.1 -Force; Set-DhcpServerv4OptionValue -OptionId 66 -Value 'pxe.lab.test'
Add-DhcpServerv4ExclusionRange -ScopeId 10.50.0.0 -StartRange 10.50.0.10 -EndRange 10.50.0.20
Add-DhcpServerv4Reservation -ScopeId 10.50.0.0 -IPAddress 10.50.0.30 -ClientId 00-15-5D-00-00-30 -Description Printer
Add-DhcpServerv4Lease -ScopeId 10.50.0.0 -IPAddress 10.50.0.60 -ClientId 00-15-5D-00-00-60 -AddressState Active -HostName pc60 -LeaseExpiryTime (Get-Date).AddDays(5)
function State { [ordered]@{ scopes = @(Get-DhcpServerv4Scope | ForEach-Object { "$($_.ScopeId)|$($_.StartRange)|$($_.EndRange)|$($_.LeaseDuration)|$($_.State)" }); options = @(Get-DhcpServerv4OptionValue -All | ForEach-Object { "$($_.OptionId)=$($_.Value -join ',')" }; Get-DhcpServerv4Scope | ForEach-Object { Get-DhcpServerv4OptionValue -ScopeId $_.ScopeId -All | ForEach-Object { "$($_.OptionId)=$($_.Value -join ',')" } }); exclusions = @(Get-DhcpServerv4ExclusionRange | ForEach-Object { "$($_.StartRange)-$($_.EndRange)" }); reservations = @(Get-DhcpServerv4Scope | Get-DhcpServerv4Reservation | ForEach-Object { "$($_.IPAddress)|$($_.ClientId)|$($_.Description)" }); leases = @(Get-DhcpServerv4Scope | Get-DhcpServerv4Lease -AllLeases | ForEach-Object { "$($_.IPAddress)|$($_.ClientId)|$($_.HostName)|$($_.AddressState)" }) } | ConvertTo-Json }
$before = State; $before
New-Item -ItemType Directory C:\dhcp -Force | Out-Null; Export-DhcpServer -File C:\dhcp\dhcp.xml -Leases -Force; "export $((Get-Item C:\dhcp\dhcp.xml).Length) bytes"
Get-DhcpServerv4Scope | Remove-DhcpServerv4Scope -Force; Remove-DhcpServerv4OptionValue -OptionId 66; "emptied: $(@(Get-DhcpServerv4Scope).Count) scopes"
Select-String C:\dhcp\dhcp.xml -Pattern 'Nap' | ForEach-Object { $_.Line.Trim() }
try { Import-DhcpServer -File C:\dhcp\dhcp.xml -BackupPath C:\dhcp\before -Leases -ScopeOverwrite -Force; 'import: clean' } catch { "import error: $($_.Exception.Message)"; "after the error: $(@(Get-DhcpServerv4Scope).Count) scopes"
  Import-DhcpServer -File C:\dhcp\dhcp.xml -BackupPath C:\dhcp\before2 -Leases -ScopeOverwrite -Force -ErrorAction Continue 2>&1 | Out-String; "with ErrorAction Continue: $(@(Get-DhcpServerv4Scope).Count) scopes; same: $((State) -eq $before)"
  Get-DhcpServerv4Scope | Remove-DhcpServerv4Scope -Force; Remove-DhcpServerv4OptionValue -OptionId 66 -ErrorAction SilentlyContinue
  [xml]$x = Get-Content C:\dhcp\dhcp.xml -Raw; @($x.SelectNodes("//*[starts-with(local-name(),'Nap')]")) | ForEach-Object { $null = $_.ParentNode.RemoveChild($_) }; $x.Save('C:\dhcp\clean.xml')
  Import-DhcpServer -File C:\dhcp\clean.xml -BackupPath C:\dhcp\before3 -Leases -ScopeOverwrite -Force; "without Nap elements: $(@(Get-DhcpServerv4Scope).Count) scopes" }
$after = State; "same after import: $($before -eq $after)"; if ($before -ne $after) { $after; throw 'different' }
Set-DhcpServerv4Scope -ScopeId 10.50.0.0 -State InActive; "state $((Get-DhcpServerv4Scope).State)"; Get-Command Get-DhcpServerInDC, Add-DhcpServerInDC, Remove-DhcpServerInDC | Format-Table Name | Out-String
