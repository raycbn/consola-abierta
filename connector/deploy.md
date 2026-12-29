# Deploying the connector

The live function (`mcp`, Supabase) is two small files. The code is imported from this repository at an exact commit, so what runs is what you can read here. New dates need no deployment: the connector reads `support-dates.json` from the website.

`deno.json`

```json
{ "imports": { "@modelcontextprotocol/server": "npm:@modelcontextprotocol/server@2.6.0", "zod": "npm:zod@4" } }
```

`index.ts`

```ts
import { serve } from "https://raw.githubusercontent.com/raycbn/consola-abierta/COMMIT/assets/tools/ai-connector.js";

const url = Deno.env.get("SUPABASE_URL"), key = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY") ?? "";
// Daily totals by tool and language. Nothing that the assistant sends is stored.
const count = (tool: string, language: string) => {
  const sent = fetch(`${url}/rest/v1/rpc/contar`, { method: "POST", headers: { apikey: key, authorization: `Bearer ${key}`, "content-type": "application/json" }, body: JSON.stringify({ p_event: `ia:${tool}:${language}` }) }).catch(() => {});
  // @ts-ignore provided by the platform
  EdgeRuntime.waitUntil(sent);
};
Deno.serve(serve({ count }));
```

After deploying, run the connector test with `MCP_URL`.
