#!/usr/bin/env bash
# Runs laps-overdue.ps1's search and rules against a throwaway Samba domain with the Windows LAPS attribute.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
systemctl stop smbd nmbd winbind samba-ad-dc 2>/dev/null || true; rm -f /etc/samba/smb.conf
PASS="$(openssl rand -hex 16)aA1"
samba-tool domain provision --realm=LAB.TEST --domain=LAB --adminpass="$PASS" --server-role=dc --dns-backend=NONE >/dev/null 2>&1
DB=/var/lib/samba/private/sam.ldb; S=CN=Schema,CN=Configuration,DC=lab,DC=test
printf "dn: CN=ms-LAPS-PasswordExpirationTime,$S\nchangetype: add\nobjectClass: attributeSchema\nattributeID: 1.2.840.113556.1.6.44.1.1\nlDAPDisplayName: msLAPS-PasswordExpirationTime\nattributeSyntax: 2.5.5.16\noMSyntax: 65\nisSingleValued: TRUE\n" > /tmp/a.ldif
ldbmodify -H "$DB" --option="dsdb:schema update allowed=true" /tmp/a.ldif
printf "dn: CN=Computer,$S\nchangetype: modify\nadd: mayContain\nmayContain: msLAPS-PasswordExpirationTime\n" > /tmp/b.ldif
ldbmodify -H "$DB" --option="dsdb:schema update allowed=true" /tmp/b.ldif
ft() { python3 -c "import time; print(int((time.time() + $1*86400 + 11644473600) * 10**7))"; }
add() { # name, last logon days ago, expires in days (or none), uac
  samba-tool computer create "$1" >/dev/null
  printf "dn: CN=$1,CN=Computers,DC=lab,DC=test\nchangetype: modify\nreplace: operatingSystem\noperatingSystem: Windows Server 2022 Standard\n-\nreplace: lastLogonTimestamp\nlastLogonTimestamp: $(ft -$2)\n" | ldbmodify -H "$DB" --relax >/dev/null
  printf "dn: CN=$1,CN=Computers,DC=lab,DC=test\nchangetype: modify\nreplace: userAccountControl\nuserAccountControl: ${4:-4096}\n" | ldbmodify -H "$DB" --relax >/dev/null
  [ "$3" = none ] || printf "dn: CN=$1,CN=Computers,DC=lab,DC=test\nchangetype: modify\nreplace: msLAPS-PasswordExpirationTime\nmsLAPS-PasswordExpirationTime: $(ft $3)\n" | ldbmodify -H "$DB" --relax >/dev/null
}
add GOOD 1 20; add LATE 1 -10; add NEVER 1 none; add GONE 90 -80; add OFF 1 none 4098
mkdir -p /var/lib/samba/private/tls; samba -D --option="ldap server require strong auth=no"
for _ in $(seq 20); do ldbsearch -H ldap://127.0.0.1 -U "administrator%$PASS" -s base -b "" >/dev/null 2>&1 && break; sleep 2; done
# On Windows the script binds as the current user. Here the same file gets an explicit connection.
sed 's/DirectorySearcher("\(.*\)")$/DirectorySearcher($entry, "\1")/' "$here/laps-overdue.ps1" > /tmp/laps.ps1; diff "$here/laps-overdue.ps1" /tmp/laps.ps1 || true
sed -n 's/.*DirectorySearcher("\(.*\)")$/\1/p' "$here/laps-overdue.ps1" > /tmp/f
F=$(sed "s/\\\$since/$(ft -30)/" /tmp/f)
ldbsearch -H ldap://127.0.0.1 -U "administrator%$PASS" -b DC=lab,DC=test "$F" name operatingSystem msLAPS-PasswordExpirationTime | tee /tmp/found
[ "$(grep -oP '^name: \K.*' /tmp/found | sort | tr '\n' ' ')" = "GOOD LATE NEVER " ] && echo "PASS the search keeps active, enabled computers"
# The rest of the script (dates and status) runs unchanged on those real answers.
python3 - <<'P'
import re, json
rows = [dict(re.findall(r'^([\w-]+): (.*)$', b, re.M)) for b in open('/tmp/found').read().split('# record ')[1:]]
json.dump([{k.lower(): v for k, v in r.items() if k != 'dn'} for r in rows if 'name' in r], open('/tmp/rows.json', 'w'))
P
cat > /tmp/run.ps1 <<'P'
param($script)
$body = (Get-Content -Raw $script) -replace '(?ms)^param\([^\n]*\)\s*', '' -replace '(?m)^\$search.*$|^\$null = \$search.*$', ''
$body = $body.TrimStart(); $rest = [regex]::Match((Get-Content -Raw $script), '(?ms)^\$search(?:er)?\.FindAll\(\)(.*)$').Groups[1].Value
$GraceDays = 2; $overdueBefore = (Get-Date).ToUniversalTime().AddDays(-$GraceDays)
$found = Get-Content -Raw /tmp/rows.json | ConvertFrom-Json -AsHashtable | ForEach-Object { $h = @{}; foreach ($k in 'name','operatingsystem','mslaps-passwordexpirationtime','ms-mcs-admpwdexpirationtime') { $h[$k] = [Collections.ArrayList]@($_[$k] | Where-Object { $_ }) }; [pscustomobject]@{ Properties = $h } }
$out = Invoke-Expression ('$found' + $rest)
$out | Format-Table | Out-String
$got = ($out | ForEach-Object { "$($_.Computer)=$($_.Status)" } | Sort-Object) -join ' '
if ($got -ne 'GOOD=OK LATE=Overdue NEVER=NoPassword') { throw "FAIL $got" } else { "PASS $got" }
P
pwsh -NoProfile -File /tmp/run.ps1 "$here/laps-overdue.ps1"
# The tidy version in the repository has to search and answer the same.
tidy="$here/../../powershell/scripts/Get-LapsOverdue.ps1"
[ "$(sed -n 's/^\$filter = "\(.*\)"$/\1/p' "$tidy")" = "$(cat /tmp/f)" ] && echo "PASS the same search"
pwsh -NoProfile -File /tmp/run.ps1 "$tidy"
