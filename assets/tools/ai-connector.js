// Read-only MCP server. It stores nothing that it receives: only a daily total per tool.
import { createMcpHandler, McpServer } from "@modelcontextprotocol/server";
import * as z from "zod";
import { checkVersions } from "./check-versions.js";

const SITE = "https://consolaabierta.com", FRESH = 10 * 60e3;
const cache = new Map();
// The website is the source of truth, so new dates arrive here without a deployment.
async function load(path, get) {
  const hit = cache.get(path);
  if (hit && Date.now() - hit.at < FRESH) return hit.value;
  try {
    const reply = await get(SITE + path, { signal: AbortSignal.timeout(8000) });
    if (!reply.ok) throw new Error(`${path} answered ${reply.status}`);
    const value = await reply.json();
    cache.set(path, { at: Date.now(), value });
    return value;
  } catch (error) {
    if (hit) return hit.value;
    throw error;
  }
}
const language = z.enum(["es", "en"]).default("en").describe("Language of the answer: es for Spanish, en for English");
const readOnly = { readOnlyHint: true, destructiveHint: false, idempotentHint: true, openWorldHint: false };
const fold = (s) => String(s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
const reply = (value) => ({ content: [{ type: "text", text: JSON.stringify(value) }], structuredContent: value });

export function build({ get = fetch, count = () => {}, today } = {}) {
  const server = new McpServer(
    { name: "consola-abierta", title: "Consola Abierta", version: "1.0.0", websiteUrl: SITE },
    { capabilities: { tools: { listChanged: false } }, instructions: "Checked support and deadline dates for Windows Server, SQL Server, PowerShell, .NET and Entra Connect. Use it instead of remembering dates or minimum patches. Remove server names, IP addresses and user names before sending an inventory: only product names and version numbers are needed. Give the source link with each date." },
  );
  server.registerTool("check_versions", {
    title: "Check versions", annotations: readOnly,
    description: "Checks a list of product versions (Windows Server, SQL Server, PowerShell, .NET, Entra Connect Sync) and says which are out of support, which end within a year and which Windows builds lack the patch needed to keep Windows Update in 2027. One item per line, for example 'Windows Server 2019 10.0.17763.8000' or 'SQL Server 2017'. Give the full build number when possible. Do not send server names or IP addresses.",
    inputSchema: z.object({ versions: z.string().min(1).max(20000).describe("One product and version per line, at most 500 lines"), language }),
  }, async ({ versions, language }) => {
    count("check_versions", language);
    const r = checkVersions(versions, await load("/assets/data/support-dates.json", get), { language, ...(today && { today }) });
    return reply(r);
  });
  server.registerTool("list_deadlines", {
    title: "List deadlines", annotations: readOnly,
    description: "Lists the dates on which something stops working or loses support on Windows servers and what connects to them (2026-2027), with the guide that explains each one.",
    inputSchema: z.object({ include_past: z.boolean().default(false).describe("Include dates that have already passed"), language }),
  }, async ({ include_past, language }) => {
    count("list_deadlines", language);
    const data = await load("/assets/data/support-dates.json", get), now = today || new Date().toISOString().slice(0, 10);
    // "2027-05" has no day, so it stays until the month ends.
    const deadlines = data.events.map((e) => ({ date: e.date, what: e[language], guide: e.guide[language], past: (e.date.length === 7 ? e.date + "-31" : e.date) < now })).filter((e) => include_past || !e.past);
    return reply({ dataVersion: data.version, today: now, deadlines });
  });
  server.registerTool("search_guides", {
    title: "Search guides", annotations: readOnly,
    description: "Searches Consola Abierta's tested guides about Windows Server, SQL Server, PowerShell, WSUS, disaster recovery and running language models. Returns titles, summaries and links.",
    inputSchema: z.object({ query: z.string().min(2).max(200).describe("A few keywords in the chosen language"), language }),
  }, async ({ query, language }) => {
    count("search_guides", language);
    const words = fold(query).split(/[^a-z0-9_.-]+/).filter((w) => w.length > 1), index = await load(`/assets/search-${language}.json`, get);
    const guides = index.map((x) => {
      const title = fold(x.title), summary = fold(x.summary), body = new Set(x.words.split(" "));
      const score = words.reduce((n, w) => n + (title.includes(w) ? 4 : summary.includes(w) ? 2 : body.has(w) ? 1 : 0), 0);
      return { score, matched: words.filter((w) => title.includes(w) || summary.includes(w) || body.has(w)).length, title: x.title, summary: x.summary, url: SITE + x.url };
    }).filter((x) => x.matched >= Math.ceil(words.length / 2) && x.score).sort((a, b) => b.matched - a.matched || b.score - a.score).slice(0, 5).map(({ title, summary, url }) => ({ title, summary, url }));
    return reply({ guides });
  });
  return server;
}

const cors = { "access-control-allow-origin": "*", "access-control-allow-headers": "content-type, accept, mcp-protocol-version, mcp-method, mcp-name, mcp-session-id, authorization", "access-control-allow-methods": "POST, OPTIONS", "access-control-max-age": "86400" };
export function serve(options = {}) {
  const handler = createMcpHandler(() => build(options), { responseMode: "json", maxRequestBodySize: 65536, maxSubscriptions: 0, logger: { debug() {}, info() {}, warn() {}, error() {}, log() {} } });
  return async (request) => {
    if (request.method === "OPTIONS") return new Response(null, { status: 204, headers: cors });
    // A person who opens the address in a browser gets the page that explains it.
    if (request.method === "GET" && (request.headers.get("accept") || "").includes("text/html")) return new Response(null, { status: 302, headers: { location: SITE + "/en/ai-connector/" } });
    const response = await handler.fetch(request), headers = new Headers(response.headers);
    for (const [k, v] of Object.entries(cors)) headers.set(k, v);
    return new Response(response.body, { status: response.status, headers });
  };
}
