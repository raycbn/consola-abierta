#!/usr/bin/env bash
# Creates a throwaway domain and checks which computers the search of inventory.ps1 finds.
set -euo pipefail
systemctl stop smbd nmbd winbind samba-ad-dc 2>/dev/null || true
rm -f /etc/samba/smb.conf
PASS="$(openssl rand -hex 16)aA1"
samba-tool domain provision --realm=LAB.TEST --domain=LAB --adminpass="$PASS" --server-role=dc --dns-backend=NONE >/dev/null 2>&1
DB=/var/lib/samba/private/sam.ldb
stamp() { python3 -c "import time; print(int((time.time() - $1*86400 + 11644473600) * 10**7))"; }
add() { # name, os, days since last logon, disabled
  samba-tool computer create "$1" >/dev/null
  printf 'dn: CN=%s,CN=Computers,DC=lab,DC=test\nchangetype: modify\nreplace: operatingSystem\noperatingSystem: %s\n-\nreplace: lastLogonTimestamp\nlastLogonTimestamp: %s\n-\nreplace: dNSHostName\ndNSHostName: %s.lab.test\n' "$1" "$2" "$(stamp "$3")" "${1,,}" | ldbmodify -H "$DB" --relax >/dev/null
  printf 'dn: CN=%s,CN=Computers,DC=lab,DC=test\nchangetype: modify\nreplace: userAccountControl\nuserAccountControl: %s\n' "$1" "$([ "${4:-}" = disabled ] && echo 4098 || echo 4096)" | ldbmodify -H "$DB" --relax >/dev/null
  return 0
}
add SRV1 "Windows Server 2022 Standard" 3
add SRV2 "Windows Server 2016 Datacenter" 40
add OLD1 "Windows Server 2019 Standard" 200
add OFF1 "Windows Server 2019 Standard" 1 disabled
add PC1 "Windows 11 Enterprise" 1
add CLU1 "Windows Server 2022 Datacenter" 1
printf 'dn: CN=CLU1,CN=Computers,DC=lab,DC=test\nchangetype: modify\nadd: servicePrincipalName\nservicePrincipalName: MSClusterVirtualServer/clu1.lab.test\n' | ldbmodify -H "$DB" --relax >/dev/null
FILTER=$(grep -oP 'DirectorySearcher\(\$root, "\K[^"]+' "$(dirname "$0")/../../assets/tools/inventory.ps1" | sed "s/\\\$since/$(stamp 60)/")
echo "$FILTER"
samba -D
for _ in $(seq 20); do ldbsearch -H ldap://127.0.0.1 -U "administrator%$PASS" -s base -b "" >/dev/null 2>&1 && break; sleep 2; done
ldbsearch -H "$DB" '(cn=SRV1)' operatingSystem objectCategory lastLogonTimestamp userAccountControl
# Through LDAP, as Windows does.
ldbsearch -H ldap://127.0.0.1 -U "administrator%$PASS" -b DC=lab,DC=test "$FILTER" dNSHostName > /tmp/found || { cat /tmp/found; exit 1; }
FOUND=$(cat /tmp/found | { grep -oP '^dNSHostName: \K.*' || true; } | sort | tr '\n' ' ')
echo "Found: $FOUND"
[ "$FOUND" = "srv1.lab.test srv2.lab.test " ]
echo "PASS only the two active servers"
