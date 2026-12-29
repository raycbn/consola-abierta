slug: secure-boot-certificates-windows-server
title: Secure Boot certificates on Windows Server
h1: Secure Boot certificates on Windows Server: how to tell whether your servers already have the 2023 ones
description: The 2011 Secure Boot certificates have expired. A read-only script shows which servers have the 2023 ones, plus the steps to update the rest.
deck: The registry value everyone checks can say “Updated” on a server with Secure Boot switched off. We saw it in the lab. Here is a more reliable check.
crumb: Secure Boot certificates
labels: Systems & Infrastructure · IT Operations
topics: systems-infrastructure it-operations
read: 6 min
date: 2026-12-29
summary: A read-only script that looks at the certificates in the firmware, what each result means and what to do when the update gets stuck.
status: Script tested on Windows Server 2022 and 2025 with Secure Boot off · other cases tested with simulated firmware
aside: Product = Windows Server 2012 (ESU) to 2025 | Date = The three 2011 certificates expired between June and October 2026 | Audience = System administration | Main risk = Losing new boot protections without noticing | Validation = Script tested in a public lab
next: Other certificates | Windows Update certificates in 2027 | /en/analysis/windows-update-certificates-2027/ | The minimum patch each version needs. || What comes next | Microsoft deadlines in 2027 | /en/analysis/microsoft-deadlines-2027/ | A calendar for servers, with a file for your diary. || Looking further ahead | What Windows Server 2028 removes | /en/analysis/windows-server-2028-removed-features/ | It also requires UEFI boot.
---
> **In short** A server with the 2011 certificates still starts and still gets patches, but it stops receiving new protections for the boot process. Do not rely on `UEFICA2023Status` alone: also check that Secure Boot is on and which certificates the firmware holds. The script on this page does all three.

## What expired and what happens now {#expired | What expired}
Secure Boot only lets a machine start software signed by someone it trusts. That trust is a set of certificates stored in the firmware of each machine, physical or virtual. [The 2011 ones have now expired](https://support.microsoft.com/en-us/servicing/os/secure-boot/2025/06/windows-secure-boot-certificate-expiration-and-ca-updates):
| 2011 certificate | Expired | 2023 replacement |
|---|---|---|
| Microsoft Corporation KEK CA 2011 | 24 June 2026 | Microsoft Corporation KEK 2K CA 2023 |
| Microsoft UEFI CA 2011 (third parties) | 27 June 2026 | Microsoft UEFI CA 2023 and Microsoft Option ROM UEFI CA 2023 |
| Microsoft Windows Production PCA 2011 | 19 October 2026 | Windows UEFI CA 2023 |
Nothing breaks straight away. [Microsoft says](https://support.microsoft.com/en-US/servicing/os/secure-boot/2026/02/when-secure-boot-certificates-expire-on-windows-devices) the machine starts and updates as usual, but no longer gets new protections for the boot manager or the lists of revoked signatures.

## Do servers update themselves? {#automatic | Is it automatic?}
Do not count on it. There are two automatic routes, and they are easy to confuse:
- **Microsoft's gradual rollout (CFR).** [Windows Server is not part of it](https://www.microsoft.com/en-us/windows-server/blog/2026/02/23/prepare-your-servers-for-secure-boot-certificate-updates/). That is why Microsoft asks administrators to start the change by hand on servers that did not ship with the new certificates.
- **Monthly patches.** Those for Windows Server 2025, [such as October's](https://support.microsoft.com/en-us/servicing/os/windows-server/2026/10/kb5126646-windows-server-2025-security-update), do extend automatic delivery, but only to machines Microsoft rates as “high confidence”.
So some servers will already be done and others will not. You have to measure it.

## Why the registry is not enough {#registry | The registry misleads}
The usual check is to read `UEFICA2023Status` and look for `Updated`. We tried it on two public GitHub machines, both with Secure Boot **off** and with the same four certificates in KEK and DB:
| | Windows Server 2022 | Windows Server 2025 |
|---|---|---|
| Secure Boot | Off | Off |
| 2023 certificates in KEK and DB | Yes | Yes |
| `UEFICA2023Status` | `Updated` | `InProgress` |
| `UEFICA2023Error` | None | `0x80071149` |
The first server looks finished, yet Secure Boot is not protecting it. The second looks broken, yet that code only means “Secure Boot is not enabled on this machine”. We do not know why they ended up in different states.

## Check your servers {#check | Checking}
The script only reads. It checks whether Secure Boot is on, extracts the certificates from the firmware, translates the error and shows the latest event. [Download Get-SecureBootCertStatus.ps1](/assets/resources/Get-SecureBootCertStatus.ps1)
```
# Windows PowerShell 5.1, as administrator
.\Get-SecureBootCertStatus.ps1

# Several servers at once, with the result in a file
Invoke-Command -ComputerName (Get-Content .\servers.txt) -FilePath .\Get-SecureBootCertStatus.ps1 |
  Export-Csv .\secure-boot.csv -NoTypeInformation -Encoding UTF8
```
Real output on Windows Server 2025, without the computer name and empty fields:
```
System           : Windows Server 2025 Datacenter
Verdict          : Not applicable: Secure Boot is off
SecureBoot       : Off
Status           : InProgress
BootManager2023  : False
Error            : 0x80071149 Secure Boot is not enabled on this machine
AvailableUpdates : 0x8402
Task             : Disabled
```
| `Verdict` | What it means | What to do |
|---|---|---|
| `Done` | Certificates in place and Windows confirms it | Nothing |
| `Pending` | Certificates missing; see `Missing` | Start the change |
| `In progress` | Started, no errors | Wait for the task or restart |
| `Almost` | The new boot manager is missing | Restart and check again |
| `Blocked` | There is an error | See the event table |
| `Check` | Certificates present, but Windows reports nothing | Confirm with the manufacturer |
| `Not applicable` | BIOS boot, or Secure Boot is off | Decide whether it should stay that way |

## Start the change {#update | Updating}
> **This does change the firmware** Start with test servers. Install Windows patches and the manufacturer's firmware first, and keep the BitLocker recovery key at hand. The Microsoft pages we read give no procedure to undo it.
This is [Microsoft's procedure](https://support.microsoft.com/en-us/servicing/os/secure-boot/2025/09/registry-key-updates-for-secure-boot-windows-devices-with-it-managed-updates), and it needs Secure Boot switched on:
```
reg add HKLM\SYSTEM\CurrentControlSet\Control\SecureBoot /v AvailableUpdates /t REG_DWORD /d 0x5944 /f
Start-ScheduledTask -TaskName "\Microsoft\Windows\PI\Secure-Boot-Update"
```
1. Wait for `AvailableUpdates` to drop to `0x4100`: the certificates are in and the boot manager is left.
2. Restart the server and run the task again.
3. The final value is `0x4000`. Run the script: it should say `Done`, and the System log should have event 1808.
If you do not start the task by hand, it runs at startup and every 12 hours. For many servers there is [a Group Policy setting](https://support.microsoft.com/en-us/servicing/os/secure-boot/2025/09/group-policy-objects-gpo-method-of-secure-boot-for-windows-devices-with-it-managed-updates). Use only one method per server.

## If it gets stuck {#events | If it gets stuck}
The events are in the System log, most of them with source TPM-WMI:
| Event | Meaning | What to do |
|---|---|---|
| 1032 | Conflicts with the BitLocker configuration | Suspend it for two restarts, then turn it back on |
| 1795 | The firmware rejected the change | Update the firmware. On Hyper-V, see below |
| 1796 | Unexpected error; the message says which | Read the code. Windows retries on restart |
| 1800 | A restart is needed | Restart |
| 1802 | Known firmware fault | Ask the manufacturer |
| 1803 | No KEK signed by the manufacturer | Ask the manufacturer. On Hyper-V, patch the virtual machine |
| 1808 | Finished | Nothing |
- **Hyper-V:** event 1795 with “The media is write protected” was [a known issue](https://support.microsoft.com/en-us/servicing/os/secure-boot/2026/03/known-issues-and-resolutions-for-secure-boot-certificates-updates). The March 2026 patches fix it, or April's on Windows Server 2025, installed **on both the host and the virtual machine**.
- **VMware:** follow [Broadcom article 423893](https://knowledge.broadcom.com/external/article?articleNumber=423893). We could not read it in full or test it.
- **Resetting the firmware:** if it goes back to factory values without the 2023 certificate, [the server may not start](https://support.microsoft.com/en-us/servicing/os/secure-boot/2025/09/frequently-asked-questions-about-the-secure-boot-update-process) and you need a recovery USB drive. Write it down in [the recovery plan](/en/analysis/recovery-plan-after-migration/).

> **Many servers?** The [2027 review](/en/2027-review/) (€49) looks at all of them, sorts what expires and checks the plan your AI writes.

## Sources and limits {#sources | Sources}
- [Microsoft — Secure Boot certificate expiration](https://support.microsoft.com/en-us/servicing/os/secure-boot/2025/06/windows-secure-boot-certificate-expiration-and-ca-updates): dates and replacements.
- [Microsoft — Troubleshooting guide](https://support.microsoft.com/en-us/servicing/os/secure-boot/2026/03/secure-boot-troubleshooting-guide): order of the steps and `AvailableUpdates` values.
- [Microsoft — DB and DBX update events](https://support.microsoft.com/en-us/topic/secure-boot-db-and-dbx-variable-update-events-37e47cf8-608b-4a87-8175-bdead630eb69): what each event means.
- [Microsoft — Prepare your servers](https://www.microsoft.com/en-us/windows-server/blog/2026/02/23/prepare-your-servers-for-secure-boot-certificate-updates/): why Windows Server is different.
- [Code and tests on GitHub](https://github.com/raycbn/consola-abierta/tree/main/labs/secure-boot): the lab can be repeated.
Review: 29 December 2026. We have not tested the full change on a server with Secure Boot on, nor the script on Windows Server 2012, 2016 or 2019 or on physical hardware.
