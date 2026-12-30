#!/bin/bash
# The scripts are the ones the site publishes and tests. "sync.sh" copies them here; "sync.sh --check" fails if one differs.
cd "$(dirname "$0")/.." || exit 1
status=0
while read -r from to; do
  if [ "$1" = --check ]; then cmp -s "$from" "powershell/scripts/$to" || { echo "Different: $to"; status=1; }; else cp "$from" "powershell/scripts/$to"; fi
done <<'L'
assets/tools/inventory.ps1 inventory.ps1
assets/resources/Get-SecureBootCertStatus.ps1 Get-SecureBootCertStatus.ps1
assets/resources/Get-UnsignedNtlmClient.ps1 Get-UnsignedNtlmClient.ps1
assets/resources/Get-WindowsServer2028Readiness.ps1 Get-WindowsServer2028Readiness.ps1
assets/resources/Get-WsusInventory.ps1 Get-WsusInventory.ps1
labs/guides-2027/ews-search.ps1 Find-EwsUsage.ps1
labs/guides-2027/smb1-report.ps1 Get-Smb1Client.ps1
labs/guides-2027/laps-overdue.ps1 Get-LapsOverdue.ps1
labs/guides-2027/sql-2017.sql Get-SqlInstanceSupport.sql
L
[ "$1" = --check ] && [ $status = 0 ] && echo "SCRIPTS ARE CURRENT"
exit $status
