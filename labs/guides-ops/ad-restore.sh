#!/usr/bin/env bash
# A domain is backed up, destroyed and restored in Samba, and then checked. It rehearses the method, not Microsoft's tool.
set -euo pipefail
systemctl stop smbd nmbd winbind samba-ad-dc 2>/dev/null || true; rm -f /etc/samba/smb.conf
P="$(openssl rand -hex 16)aA1"; samba-tool domain provision --realm=LAB.TEST --domain=LAB --adminpass="$P" --server-role=dc --dns-backend=SAMBA_INTERNAL >/dev/null 2>&1
samba-tool ou create OU=Finance >/dev/null; for u in ana luis marta; do samba-tool user create $u "$P$u" --userou=OU=Finance >/dev/null; done; samba-tool group add Payroll >/dev/null; samba-tool group addmembers Payroll ana,marta >/dev/null
mkdir -p /tmp/b; t=$(date +%s); samba-tool domain backup offline --targetdir=/tmp/b >/dev/null 2>&1; echo "backup $(( $(date +%s) - t )) s, $(du -h /tmp/b/*.bz2 | cut -f1)"
samba-tool user create late "$P"x >/dev/null; samba-tool ou delete OU=Finance --force-subtree-delete >/dev/null; echo "after the accident: $(samba-tool user list | grep -cE '^(ana|luis|marta)$' || true) of 3 users"
t=$(date +%s); samba-tool domain backup restore --backup-file=$(ls /tmp/b/*.bz2) --newservername=DC2 --targetdir=/tmp/restored >/dev/null 2>&1; echo "restore $(( $(date +%s) - t )) s"
C="--configfile=/tmp/restored/etc/smb.conf"
echo "users back: $(samba-tool user list $C | grep -cE '^(ana|luis|marta)$') of 3"; echo "group: $(samba-tool group listmembers Payroll $C | sort | tr '\n' ' ')"; echo "created after the backup, lost: $(samba-tool user list $C | grep -c '^late$' || true)"
samba -D $C --option='ldap server require strong auth=no'; sleep 8
for u in ana luis; do ldbsearch -H ldap://127.0.0.1 -U "LAB\\$u%$P$u" -s base -b DC=lab,DC=test dn >/dev/null 2>&1 && echo "sign-in $u OK" || echo "sign-in $u FAILED"; done
samba-tool dbcheck --cross-ncs $C | tail -1; samba-tool computer list $C
