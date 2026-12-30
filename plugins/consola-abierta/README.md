# Consola Abierta

Reviews which of your Microsoft servers and products are out of support or have a 2027 deadline, using dates that were checked against Microsoft's pages.

It crosses, every day, the build in which Microsoft fixes each vulnerability with CISA's list of exploited ones. That is thousands of records per server version, which an assistant cannot work out in a conversation.

Assistants often give a wrong end-of-support date or minimum patch with confidence. This plugin gives Claude a place to look them up, and a method to turn an inventory into an ordered plan.

## What it contains

- **Skill `server-support-review`**: how to go from a list of versions to a plan ordered by date, with a source for each item.
- **Connector `consola-abierta`**: a remote, read-only MCP server with twelve tools.

| Tool | What it does |
|---|---|
| `check_versions` | Checks a list of product versions. For Windows Server builds it also says how many security fixes are missing and which of those flaws have confirmed exploitation |
| `plan_patching` | Orders Windows Server builds by urgency, with what to install and what risk is left after each step |
| `compare_inventories` | Compares two lists of the same machines: what improved and what got worse |
| `latest_patches` | Says which security update to install now on Windows Server, Windows 11, SQL Server and Exchange |
| `explain_update` | What a Windows Server update changes, what to test afterwards, how to check it and how to remove it |
| `change_plan` | The facts of a change request: checks, tests, when to stop and the way back |
| `review_script` | Retired commands, risks, changes and silenced errors in a script, with their lines |
| `lookup_fix` | Explains a KB or a CVE: what it fixes, whether it was superseded and whether it is exploited |
| `list_deadlines` | Lists the 2026-2027 deadlines and their guides |
| `get_inventory_script` | Returns a read-only PowerShell script that lists the installed versions |
| `search_guides` | Searches the guides on consolaabierta.com |
| `read_guide` | Returns the text of one guide |

It covers Windows Server, Windows 10 and 11, SQL Server, Exchange, SharePoint, System Center, Office LTSC, PowerShell, .NET and Entra Connect.

## Try it

- "Which of these servers lack fixes for flaws that are being exploited? Order them by urgency."
- "What do I install this month? Make the plan in waves."
- "I have Windows Server 2016, SQL Server 2017 and Exchange 2019. What loses support first?"
- "Will a Windows Server 2019 on build 17763.8000 keep getting Windows Update in 2027?"
- "Give me a script to list the versions on my servers, then review the output."
- "Make a month-by-month plan for the 2027 Microsoft deadlines that affect me."

## What it sends and what it runs

- The connector is at `https://qulqexysemiutguedwny.supabase.co/functions/v1/mcp`. It needs no account or key. It receives only what Claude sends to its tools: product versions, search words, the address of a guide or, if you ask for a script review, the text of that script. Take out passwords and server names first. It does not store them. It adds up uses per tool, language and day.
- The plugin has no hooks, commands or local programs. It runs nothing on your machine.
- `get_inventory_script` returns text. Whether to run the script is your decision. It only reads, sends nothing and leaves out server names.
- The skill asks Claude to remove server names, IP addresses and user names before it checks a list. Leave them out if you can.

[Privacy policy](https://consolaabierta.com/en/privacy/)

## Limits

It compares versions with dates. It does not see your servers, or know whether you bought paid patches (ESU) or update through WSUS. Open the source link before you decide.

## Help

If a tool does not answer, check that the address above is reachable from your network, and try again in a minute. If a product is not recognised, the answer says so. Report a wrong date in the [issues of the repository](https://github.com/raycbn/consola-abierta/issues) or through the [contact page](https://consolaabierta.com/en/contact/).

Consola Abierta is an independent publication. It is not affiliated with Microsoft or Anthropic.

Licence: CC BY 4.0.
