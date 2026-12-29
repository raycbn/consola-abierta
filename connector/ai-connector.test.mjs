import test, { before, after } from "node:test";
import assert from "node:assert/strict";
import http from "node:http";
import { readFileSync } from "node:fs";
import { serve } from "../assets/tools/ai-connector.js";
import { Client as Old } from "@modelcontextprotocol/sdk/client/index.js";
import { StreamableHTTPClientTransport as OldT } from "@modelcontextprotocol/sdk/client/streamableHttp.js";
import * as New from "@modelcontextprotocol/client";
const W = process.cwd(), counted = [];
const get = async (u) => new Response(readFileSync(W + new URL(u).pathname));
const URLX = process.env.MCP_URL; let server, url;
before(async () => {
  if (URLX) { url = new URL(URLX); return; }
  const f = serve({ get, count: (...a) => counted.push(a.join(":")), today: "2026-12-29" });
  server = http.createServer(async (q, s) => { const c = []; for await (const x of q) c.push(x); const r = await f(new Request("http://x" + q.url, { method: q.method, headers: q.headers, body: c.length ? Buffer.concat(c) : undefined })); s.writeHead(r.status, Object.fromEntries(r.headers)); s.end(Buffer.from(await r.arrayBuffer())); });
  await new Promise((r) => server.listen(0, "127.0.0.1", r)); url = new URL(`http://127.0.0.1:${server.address().port}/mcp`);
});
after(() => server?.close());
const flow = async (c) => {
  const { tools } = await c.listTools(); assert.deepEqual(tools.map((t) => t.name).sort(), ["check_versions", "list_deadlines", "search_guides"]); assert.ok(tools.every((t) => t.annotations.readOnlyHint));
  const r = await c.callTool({ name: "check_versions", arguments: { versions: "Windows Server 2019 10.0.17763.8000\nSQL Server 2016", language: "es" } });
  assert.deepEqual(r.structuredContent.results.map((x) => x.product), ["SQL Server 2016", "Windows Server 2019"]); assert.match(r.structuredContent.results[1].notes.join(), /17763\.9020/);
  const d = await c.callTool({ name: "list_deadlines", arguments: {} }); assert.ok(d.structuredContent.deadlines.some((x) => x.date === "2027-05"));
  const g = await c.callTool({ name: "search_guides", arguments: { query: "sustituir WSUS", language: "es" } }); assert.ok(g.structuredContent.guides.length); assert.match(g.structuredContent.guides[0].url, /wsus/);
  const bad = await c.callTool({ name: "check_versions", arguments: { versions: "" } }).catch((e) => ({ isError: true, e })); assert.ok(bad.isError);
};
test("client from 2025", async () => { const c = new Old({ name: "t", version: "1" }); await c.connect(new OldT(url)); await flow(c); await c.close(); });
test("client from 2026-07-28", async () => { const c = new New.Client({ name: "t", version: "1" }, { versionNegotiation: { mode: { pin: "2026-07-28" } } }); await c.connect(new New.StreamableHTTPClientTransport(url)); await flow(c); await c.close(); });
test("a browser goes to the page and preflight works", async () => {
  const r = await fetch(url, { headers: { accept: "text/html" }, redirect: "manual" }); assert.equal(r.status, 302);
  assert.equal((await fetch(url, { method: "OPTIONS" })).status, 204);
});
test("a large body is refused", async () => { const r = await fetch(url, { method: "POST", headers: { "content-type": "application/json", accept: "application/json, text/event-stream" }, body: JSON.stringify({ jsonrpc: "2.0", id: 1, method: "tools/list", params: { x: "a".repeat(80000) } }) }); assert.equal(r.status, 413); });
if (!URLX) test("only the tool and language are counted", () => assert.ok(counted.every((x) => /^[a-z_]+:(es|en)$/.test(x)), counted.join()));
