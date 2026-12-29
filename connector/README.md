# AI connector and version checker

- `assets/data/support-dates.json`: the checked dates. Both tools read it.
- `assets/tools/check-versions.js`: finds versions in text and compares them. Runs in the browser and in the connector.
- `assets/tools/ai-connector.js`: MCP server (Streamable HTTP, read-only, stores nothing that it receives).
- `assets/tools/inventory.ps1`: read-only script that lists versions; its lab is `labs/inventory/lab.ps1`.
- The connector leaves out the shop on purpose: Anthropic's directory does not list software that carries promotions.
- `plugins/consola-abierta`: Claude Code plugin with the connector and the review instructions. Install: `/plugin install consola-abierta --marketplace raycbn/consola-abierta`.
- `build-exposure.py`: crosses Microsoft's fixed builds with CISA's exploited list and writes `assets/data/exposure.json` and its two pages. `exposure.yml` runs it every day.
- `connector/server.json`: entry for the official MCP Registry.

Tests: `node --test connector/check-versions.test.mjs`. The connector test needs `npm i @modelcontextprotocol/server @modelcontextprotocol/client @modelcontextprotocol/sdk zod` in a parent folder. With `MCP_URL=https://…` it checks the live one.
