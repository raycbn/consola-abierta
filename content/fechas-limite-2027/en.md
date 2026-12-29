slug: microsoft-deadlines-2027
title: Microsoft deadlines in 2027 for server admins
h1: Microsoft deadlines in 2027 for people who run servers
description: A 2027 calendar for administrators: Windows Server 2016 and SQL Server 2017 end of support, Entra Connect, EWS, NTLM signing and Windows Update certificates.
deck: Seven dates that break something if you do nothing. In order, with what fails, how to check it and a file to add them to your diary.
crumb: 2027 deadlines
labels: Systems & Infrastructure · IT Operations
topics: systems-infrastructure it-operations
read: 4 min
date: 2026-12-29
summary: A calendar of what stops working, who is affected and what to check first, with a calendar file.
status: Dates checked against Microsoft pages on 29 December 2026
aside: Scope = Windows servers and connected services | First date = 12 January 2027 | Audience = System administration · IT managers | Main risk = Finding out after it has failed | Validation = Dates checked against Microsoft
next: Start here | Windows Server 2016 out of support | /en/analysis/windows-server-2016-end-of-support/ | Four exits and an ESU cost calculator. || Looking further ahead | What Windows Server 2028 removes | /en/analysis/windows-server-2028-removed-features/ | A script tells you what you use today. || Reference | Versions and end of support | /en/lifecycle/ | Windows Server, SQL Server, PowerShell and .NET dates.
---
> **In short** The first date is 12 January, the end of Windows Server 2016. Between April and June five changes come together that really stop things: identity synchronisation, mail integrations, NTLM clients and Windows Update. Note all seven and give each one an owner.

## The calendar {#calendar | Calendar}
| Date | What happens | It affects you if | What to do |
|---|---|---|---|
| 12 January | Windows Server 2016 support ends | You have servers on 2016 | [Decide server by server](/en/analysis/windows-server-2016-end-of-support/) |
| 1 April | EWS is switched off in Exchange Online | An application reads mailboxes or calendars over EWS | [Move to Microsoft Graph](https://techcommunity.microsoft.com/blog/exchange/exchange-online-ews-your-time-is-almost-up/4492361) |
| 7 April | Entra Connect Sync stops unless it complies | You synchronise Active Directory with the cloud | [Two conditions to check](/en/analysis/entra-connect-sync-april-2027/) |
| May, no day given | Windows Server requires NTLM signing | Something that is not Windows authenticates with NTLM | [Find clients without signing](/en/analysis/ntlm-signing-required-may-2027/) |
| 17 May | Windows Update certificates expire on 2016 and 2019 | They update without WSUS and are behind | [Check the minimum patch](/en/analysis/windows-update-certificates-2027/) |
| 19 June | The same on 2022 and 2025 | The same | [Check the minimum patch](/en/analysis/windows-update-certificates-2027/) |
| 12 October | SQL Server 2017 support ends | You have SQL Server 2017 instances | [See the official page](https://learn.microsoft.com/en-us/lifecycle/products/sql-server-2017) |
[Download the dates for your calendar (.ics)](/assets/resources/microsoft-deadlines-2027.ics). It works with Outlook, Google Calendar and Apple. Each date reminds you 30 days ahead.

## Other products that end in 2027 {#others | Other products}
Nothing stops that day: they no longer get patches.
| Date | End of support |
|---|---|
| 11 January | System Center 2016, BizTalk Server 2016 and Team Foundation Server 2017 |
| 12 January | Windows 10 Enterprise LTSC 2021 and .NET Framework 4.6.2 |
| 13 April | Visual Studio 2017 |
| 12 July | Paid patches (ESU) for SQL Server 2014 |
| 12 October | Windows 11 24H2 Enterprise and Education, and Windows 11 25H2 Home and Pro |
The IoT Enterprise edition of LTSC 2021 stays supported until 2032. All the dates are in [Microsoft's 2027 list](https://learn.microsoft.com/en-us/lifecycle/end-of-support/end-of-support-2027) and in the [Windows 11 release information](https://learn.microsoft.com/en-us/windows/release-health/windows11-release-information).

## What already expired in 2026 {#past | Already expired}
If any of these is still pending, it comes before the whole calendar:
- **PowerShell 7.4 and 7.5** went out of support on 10 November. The target is [7.6 LTS](/en/analysis/powershell-7-6-enterprise-migration/).
- **SQL Server 2016** ended its extended support on 14 July.
- **Secure Boot certificates.** The 2011 ones began to expire in June 2026. On Windows Server [do not assume they renew themselves](/en/analysis/secure-boot-certificates-windows-server/): Microsoft asks an administrator to start it.
To check the last one on each server:
```
# Read-only. "Updated" is the expected value, but it is not enough.
Confirm-SecureBootUEFI
Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\SecureBoot\Servicing' -ErrorAction SilentlyContinue |
  Select-Object UEFICA2023Status, UEFICA2023Error
```
The first line has to return `True`. On two public GitHub machines with Secure Boot off, the registry said `Updated` on one and `InProgress` on the other. Use [the script that reads the certificates in the firmware](/en/analysis/secure-boot-certificates-windows-server/).

## In what order {#order | Order}
1. **This week:** count your Windows Server 2016 machines and SQL Server 2017 instances.
2. **In January:** check the version and authentication of Entra Connect. It takes ten minutes and prevents the most visible failure.
3. **Also in January:** enlarge the NTLM log. You need at least a month of data before May.
4. **In February:** ask every vendor that touches mail whether they use EWS and which day they switch.
5. **In March:** list the servers without the July 2026 patch.
> **Test recovery too** A recovery plan written in 2026 describes servers, accounts and connections that these dates will change. See [what to update in the plan after a migration](/en/analysis/recovery-plan-after-migration/).

## What is not here {#scope | Not included}
This list covers Windows servers and what connects to them. It does not include Teams, SharePoint, Azure or licensing changes. Nor does it include dates Microsoft has not confirmed: WSUS, for example, goes away with Windows Server 2028, which has no date.

> **Check your list now** Paste your versions into the [free checker](/en/version-checker/) and see which ones affect you.

> **Many servers?** The [2027 review](/en/2027-review/) (€49) looks at all of them, sorts what expires and checks the plan your AI writes.

## Sources and limits {#sources | Sources}
- [Microsoft — Windows Server 2016 lifecycle](https://learn.microsoft.com/en-us/lifecycle/products/windows-server-2016): 12 January 2027.
- [Microsoft — EWS retirement in Exchange Online](https://techcommunity.microsoft.com/blog/exchange/exchange-online-ews-your-time-is-almost-up/4492361): 1 April 2027. Exchange on your own servers does not change.
- [Microsoft — Upgrade Entra Connect Sync](https://learn.microsoft.com/en-us/entra/identity/hybrid/connect/how-to-upgrade-previous-version): 7 April 2027.
- [Microsoft — NTLM signing](https://support.microsoft.com/help/5135557): November 2026 and May 2027 phases.
- [Microsoft — Windows Update certificates](https://techcommunity.microsoft.com/blog/windows-itpro-blog/prepare-for-windows-update-certificate-rotation-in-2027/4562463): 17 May and 19 June 2027.
- [Microsoft — SQL Server 2017 lifecycle](https://learn.microsoft.com/en-us/lifecycle/products/sql-server-2017): 12 October 2027.
Review: 29 December 2026. Correction on the same day: the Windows Server 2025 error we quoted only meant that Secure Boot was off. Microsoft can move dates: confirm the source before you plan.
