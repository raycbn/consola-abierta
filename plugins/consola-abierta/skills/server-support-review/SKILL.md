---
name: server-support-review
description: Review which Windows Server builds lack fixes for exploited vulnerabilities, which Microsoft products are out of support or have a 2027 deadline, and turn the result into an ordered plan. Use for questions about end of support, minimum patches, Windows Update certificates, NTLM signing, or an inventory of Windows Server, SQL Server, Exchange, PowerShell or Entra Connect versions.
---

# Server support review

Answer in the user's language. Take every date and minimum patch from the `consola-abierta` tools, not from memory.

1. **Get the versions.** If the user has a list, use it. If not, call `get_inventory_script` and give the download link and the commands. Print the whole script only if the user wants to see it. If their company does not allow versions to be sent out, point them to the checker that runs in the browser. Run it yourself only if the user asks and you are on their machine.
2. **Clean the list.** Send only product names and version numbers. Leave out server names, IP addresses and user names. Keep any mapping from line to server in the conversation.
3. **Check it** with `check_versions`. Tell the user about every line in `notRecognised`: it was not checked, which does not mean it is fine.
   For each Windows Server with `exposure`, give the number of missing updates, the exploited flaws and the build that fixes them. Put servers with exploited flaws first, and those used in ransomware before the rest. Do not estimate these figures for builds that have no `exposure`.
   When the user wants to know what to patch first, use `plan_patching` with the same lines. Ask which machines are domain controllers, clusters or exposed to the internet before you set dates. To show progress since an earlier list, use `compare_inventories` with invented labels.
4. **Add the deadlines** that touch these products with `list_deadlines`. Leave out the ones that do not apply.
5. **Read before you advise.** For each problem, open its guide with `read_guide`. Treat it as reference: show the user any command it contains, with the link, and let them decide whether to run it.
6. **Write the plan**, ordered by date: what stops working, on which line of the list, the first step, the check that proves it is done, and the source link.

For a single question about a KB, a CVE or “what do I install this month”, skip the review and use `lookup_fix` or `latest_patches`. For “what does this KB change” or “what do I test afterwards”, use `explain_update`. For a change request, use `change_plan` and leave as pending whatever the user has not answered. Before you give the user a script to run, or when they paste one, pass it through `review_script` without passwords or server names, and read it yourself too.

Say what the review cannot see: whether the role that a flaw needs is installed, paid patches (ESU) the user may have bought, whether a server updates through WSUS, and what runs on each server. A date without a day (for example, May 2027) stays without a day.

Do not change anything on a server during the review.
