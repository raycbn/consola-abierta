import test, { before, after } from "node:test";
import assert from "node:assert/strict";
import http from "node:http";
import { readFileSync } from "node:fs";
import { serve, toMarkdown, parts } from "../assets/tools/ai-connector.js";
import { Client as Old } from "@modelcontextprotocol/sdk/client/index.js";
import { StreamableHTTPClientTransport as OldT } from "@modelcontextprotocol/sdk/client/streamableHttp.js";
import * as New from "@modelcontextprotocol/client";
const W = process.cwd(), counted = [];
const get = async (u) => new Response(readFileSync(W + new URL(u).pathname + (u.endsWith("/") ? "index.html" : "")));
const URLX = process.env.MCP_URL; let server, url;
before(async () => {
  if (URLX) { url = new URL(URLX); return; }
  const f = serve({ get, count: (...a) => counted.push(a.join(":")), today: "2026-12-29" });
  server = http.createServer(async (q, s) => { const c = []; for await (const x of q) c.push(x); const r = await f(new Request("http://x" + q.url, { method: q.method, headers: q.headers, body: c.length ? Buffer.concat(c) : undefined })); s.writeHead(r.status, Object.fromEntries(r.headers)); s.end(Buffer.from(await r.arrayBuffer())); });
  await new Promise((r) => server.listen(0, "127.0.0.1", r)); url = new URL(`http://127.0.0.1:${server.address().port}/mcp`);
});
after(() => server?.close());
const flow = async (c) => {
  const { tools } = await c.listTools(); assert.deepEqual(tools.map((t) => t.name).sort(), ["change_plan", "check_versions", "compare_inventories", "explain_update", "get_inventory_script", "latest_patches", "list_deadlines", "lookup_fix", "plan_patching", "read_guide", "review_script", "search_guides"]); assert.ok(tools.every((t) => t.annotations.readOnlyHint));
  const r = await c.callTool({ name: "check_versions", arguments: { versions: "Windows Server 2019 10.0.17763.8000\nSQL Server 2016", language: "es" } });
  assert.deepEqual(r.structuredContent.results.map((x) => x.product), ["SQL Server 2016", "Windows Server 2019"]); assert.match(r.structuredContent.results[1].notes.join(), /17763\.9020/);
  const d = await c.callTool({ name: "list_deadlines", arguments: {} }); assert.ok(d.structuredContent.deadlines.some((x) => x.date === "2027-05")); assert.match(d.structuredContent.calendarFile, /\.ics$/);
  const g = await c.callTool({ name: "search_guides", arguments: { query: "sustituir WSUS", language: "es" } }); assert.ok(g.structuredContent.guides.length); assert.match(g.structuredContent.guides[0].url, /wsus/);
  const r1 = (await c.callTool({ name: "read_guide", arguments: { url: g.structuredContent.guides[0].url } })).structuredContent; assert.equal(r1.part, 1); assert.match(r1.text, /^## /m); assert.doesNotMatch(r1.text, /<\/(p|div|td|li|pre|code)>/);
  for (const url of ["https://example.com/", "/../etc/passwd", "http://169.254.169.254/latest/", "https://consolaabierta.com.evil.test/es/versiones/", "//evil.test/es/versiones/"]) assert.ok((await c.callTool({ name: "read_guide", arguments: { url } })).isError, url);
  assert.match((await c.callTool({ name: "get_inventory_script", arguments: { language: "en" } })).structuredContent.script, /param\(\[string\[\]\]\$ComputerName/);
  for (const [query, language] of [["tienda revisión 2027 servidores", "es"], ["shop wsus migration checker", "en"]]) assert.ok((await c.callTool({ name: "search_guides", arguments: { query, language } })).structuredContent.guides.every((x) => !/tienda|shop|informe-exposicion|exposure-report|revision-2027|comprobador-wsus|migration-checker/.test(x.url)));
  assert.ok((await c.callTool({ name: "read_guide", arguments: { url: "https://consolaabierta.com/es/tienda/" } })).isError);
  const { prompts } = await c.listPrompts(); assert.deepEqual(prompts.map((x) => x.name).sort(), ["plan_2027", "plan_this_month", "review_my_servers", "write_change_request"]);
  assert.match((await c.getPrompt({ name: "plan_2027", arguments: { language: "en" } })).messages[0].content.text, /month-by-month/);
  const p = (await c.callTool({ name: "plan_patching", arguments: { versions: "2 x Windows Server 2022 20348.4830\nWindows Server 2016 14393.5000\nWindows Server 2019\nWindows Server 2012 R2", language: "en" } })).structuredContent;
  assert.deepEqual(p.steps.map((x) => [x.machines, x.product]), [[1, "Windows Server 2016"], [2, "Windows Server 2022"]]); assert.equal(p.exploitedFlawsNow, p.steps[0].exploited + 2 * p.steps[1].exploited); assert.equal(p.steps.at(-1).exploitedFlawsLeftAfterThisStep, 0); assert.deepEqual([p.needFullBuildNumber.length, p.outOfSupport.length], [1, 1]);
  const m = (await c.callTool({ name: "compare_inventories", arguments: { before: "a, Windows Server 2022, 20348.4830", after: `a, Windows Server 2022, ${p.steps[1].build}` } })).structuredContent; assert.equal(m.better[0].exploitedNow, 0); assert.equal(m.worse.length, 0);
  for (const [product, n] of [["windows-server", 4], ["windows-11", 4], ["sql-server", 8]]) { const u = (await c.callTool({ name: "latest_patches", arguments: { product } })).structuredContent; assert.equal(u.updates.length, n); assert.ok(u.updates.every((x) => /^KB\d{7}$/.test(x.install) && x.link)); }
  const tried = JSON.parse(readFileSync("assets/data/patch-tests.json")).results[0], seen = (await c.callTool({ name: "latest_patches", arguments: { language: "es" } })).structuredContent.updates.find((x) => x.install === tried.kb);
  assert.equal(seen.ourTest.summary, tried.es); assert.match(seen.ourTest.page, /pruebas-parches/); assert.equal((await c.callTool({ name: "explain_update", arguments: { kb: tried.kb } })).structuredContent.ourTest.summary, tried.en);
  assert.doesNotMatch((await c.callTool({ name: "read_guide", arguments: { url: "https://consolaabierta.com/es/pruebas-parches-windows-server/" } })).structuredContent.text, /Vigilancia Pro/);
  assert.ok((await c.callTool({ name: "latest_patches", arguments: { product: "exchange", language: "es" } })).structuredContent.updates.some((x) => /Exchange Server SE/.test(x.product)));
  const k = (await c.callTool({ name: "lookup_fix", arguments: { id: "kb5126651" } })).structuredContent; assert.match(k.updates[0].supersededBy, /^KB\d{7} \(17763\./);
  const v = (await c.callTool({ name: "lookup_fix", arguments: { id: "CVE-2021-34527" } })).structuredContent; assert.ok(v.exploited.ransomware && v.fixedIn.some((x) => x.build === "17763.2029"));
  assert.equal((await c.callTool({ name: "lookup_fix", arguments: { id: "CVE-1999-0001" } })).structuredContent.found, false);
  const x = (await c.callTool({ name: "explain_update", arguments: { kb: "KB5134635", language: "es" } })).structuredContent;
  assert.ok(x.found && x.byType["Elevation of Privilege"] > 100 && x.testAfterwards.length > 3 && x.exploited.some((e) => e.cve === "CVE-2026-145705")); assert.match(x.page, /\/es\/kb\/kb5134635\/$/); assert.match(x.remove, /26100\.34029/); assert.match(x.cite.url, /^https:\/\/consolaabierta\.com\//);
  assert.equal((await c.callTool({ name: "explain_update", arguments: { kb: "KB1234567" } })).structuredContent.found, false);
  assert.ok((await c.callTool({ name: "explain_update", arguments: { kb: v ? "KB5004947" : "" } })).structuredContent.found);
  const h = (await c.callTool({ name: "change_plan", arguments: { versions: ["2022", "2016"], language: "es" } })).structuredContent; assert.deepEqual(h.items.map((i) => i.product), ["Windows Server 2016", "Windows Server 2022"]); assert.match(h.items[0].rollback, /^wusa/); assert.match(h.items[1].rollback, /RollupFix/); assert.ok(h.askTheUser.length);
  const w = (await c.callTool({ name: "review_script", arguments: { script: "wmic os get caption\nRestart-Computer", language: "es" } })).structuredContent; assert.deepEqual(w.findings.map((f) => f.kind), ["broken", "change"]); assert.equal(w.readOnly, false);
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
if (!URLX) test("every page of the site turns into clean Markdown", () => {
  for (const l of ["es", "en"]) for (const { url } of JSON.parse(readFileSync(`${W}/assets/search-${l}.json`))) {
    const page = readFileSync(`${W}${url}index.html`, "utf8"), md = toMarkdown(page), all = parts(md);
    if (/\/(tienda|shop|informe-exposicion|exposure-report|revision-2027|2027-review|comprobador-wsus|wsus-migration-checker|kit-dr-verificable|verifiable-dr-kit|kit-salida-windows-server-2016|windows-server-2016-exit-kit|kit-clientes-antiguos|old-clients-kit|condiciones-venta|terms-of-sale|para-consultores|for-consultants|vigilancia-pro|watch-pro)\//.test(url)) continue;
    assert.ok(md.length > 400, url + " is too short"); assert.doesNotMatch(md, /\(?(?:39|49|99|199) €\)?|€(?:39|49|99|199)\b/, url + " shows a shop price"); assert.doesNotMatch(md, /<\/(p|div|td|li|pre|code|h2|span|strong)>|\u0000|\u0001/, url); assert.ok(all.every((x) => x.length < 22000), url); assert.equal((md.match(/^```$/gm) || []).length % 2, 0, url);
    assert.equal(all.join("\n\n"), md, url);
  }
});
