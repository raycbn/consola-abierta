#!/usr/bin/env bash
# The search of stale-accounts.ps1 against a throwaway Samba domain.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"; systemctl stop smbd nmbd winbind samba-ad-dc 2>/dev/null || true; rm -f /etc/samba/smb.conf
P="$(openssl rand -hex 16)aA1"; samba-tool domain provision --realm=LAB.TEST --domain=LAB --adminpass="$P" --server-role=dc --dns-backend=NONE >/dev/null 2>&1; DB=/var/lib/samba/private/sam.ldb
for u in person svcspn svcnever svcoff; do samba-tool user create $u "$P$u" >/dev/null; done
samba-tool spn add HTTP/app.lab.test svcspn >/dev/null; for u in svcnever svcoff; do samba-tool user setexpiry $u --noexpiry >/dev/null; printf "dn: CN=$u,CN=Users,DC=lab,DC=test\nchangetype: modify\nreplace: userAccountControl\nuserAccountControl: $([ $u = svcoff ] && echo 66050 || echo 66048)\n" | ldbmodify -H $DB --relax >/dev/null; done
F=$(sed -n 's/.*DirectorySearcher("\(.*\)")$/\1/p' "$here/stale-accounts.ps1"); ldbsearch -H $DB "$F" sAMAccountName | grep -oP '^sAMAccountName: \K.*' | sort | tr '\n' ' ' | tee /tmp/o; echo
grep -q svcspn /tmp/o && grep -q svcnever /tmp/o && ! grep -qE 'person|svcoff|krbtgt' /tmp/o && echo "PASS the search finds enabled accounts with an SPN or a password that never expires"
