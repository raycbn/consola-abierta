// Read-only MCP server. It stores nothing that it receives: only a daily total per tool.
import { createMcpHandler, McpServer } from "@modelcontextprotocol/server";
import * as z from "zod";
import { checkVersions } from "./check-versions.js";

const SITE = "https://consolaabierta.com", FRESH = 10 * 60e3;
const cache = new Map();
// The website is the source of truth, so new dates arrive here without a deployment.
async function load(path, get, kind = "json") {
  const hit = cache.get(path);
  if (hit && Date.now() - hit.at < FRESH) return hit.value;
  try {
    const reply = await get(SITE + path, { signal: AbortSignal.timeout(8000) });
    if (!reply.ok) throw new Error(`${path} answered ${reply.status}`);
    const value = await reply[kind]();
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

// The site also has a shop. The connector is for information, so it leaves out the shop pages and the boxes that point to them.
const SHOP = /\/(?:tienda|shop|informe-exposicion|exposure-report|revision-2027|2027-review|comprobador-wsus|wsus-migration-checker|kit-dr-verificable|verifiable-dr-kit|condiciones-venta|terms-of-sale)\//;
const plain = (s) => s.replace(/<[^>]+>/g, "").replace(/&nbsp;/g, " ").replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&quot;/g, '"').replace(/&#(\d+);/g, (_, n) => String.fromCodePoint(n)).replace(/&#x([\da-f]+);/gi, (_, n) => String.fromCodePoint(parseInt(n, 16))).replace(/&amp;/g, "&");
// Turns one of this site's own pages into Markdown, so the assistant reads the text and not the layout.
export function toMarkdown(page) {
  const code = [];
  let s = (page.match(/<article class="article-body"[\s\S]*?<\/article>/) || page.match(/<div class="page-body">[\s\S]*?<\/main>/) || page.match(/<main[\s\S]*?<\/main>/) || [""])[0];
  s = s.replace(/<(script|style|svg|nav|form|button)\b[\s\S]*?<\/\1>/g, "").replace(/<div class="callout">(?:(?!<\/div>)[\s\S])*<\/div>/g, (box) => (SHOP.test(box) ? "" : box)).replace(/<a class="start-card"[^>]*>[\s\S]*?<\/a>/g, (card) => (SHOP.test(card) ? "" : card)).replace(/<section class="article-continuity"[\s\S]*?<\/section>/g, "");
  s = s.replace(/<pre[^>]*>([\s\S]*?)<\/pre>/g, (_, x) => `\n\n\u0000${code.push("```\n" + plain(x).trim() + "\n```") - 1}\u0000\n\n`).replace(/\s+/g, " ").replace(/\u0000\d+\u0000/g, "\n\n$&\n\n");
  s = s.replace(/<h([1-6])[^>]*>(.*?)<\/h\1>/g, (_, n, x) => `\n\n${"#".repeat(n)} ${x}\n\n`).replace(/<a [^>]*?href="([^"]*)"[^>]*>(.*?)<\/a>/g, (_, h, x) => (h.startsWith("#") ? x : `[${x}](${h.startsWith("/") ? SITE + h : h})`));
  s = s.replace(/<code[^>]*>(.*?)<\/code>/g, "`$1`").replace(/<(strong|b)>(.*?)<\/\1>/g, "**$2** ").replace(/<li[^>]*>/g, "\n- ").replace(/<\/thead>/g, "\u0001").replace(/<tr[^>]*>/g, "\n| ").replace(/<\/t[dh]>/g, " | ").replace(/<\/(p|div|ul|ol|table|blockquote|figure|details|summary|section)>|<br\s*\/?>/g, "\n\n");
  s = plain(s).replace(/\n\| ([^\n]*?)\s*\u0001/g, (row, x) => `\n| ${x}\n|${"---|".repeat(x.split(" | ").length - (x.trim().endsWith("|") ? 0 : 1) || 1)}`);
  s = s.replace(/[ \t]+/g, " ").replace(/ ?\n ?/g, "\n").replace(/\n{3,}/g, "\n\n").replace(/ ([.,;:])/g, "$1");
  return s.replace(/\u0000(\d+)\u0000/g, (_, n) => code[n]).trim();
}
// Long guides are read in parts, cut between paragraphs.
export function parts(text, size = 14000) {
  const out = [""];
  for (const block of text.split(/\n\n(?=[^\n])/)) {
    if (out.at(-1) && out.at(-1).length + block.length > size) out.push("");
    out[out.length - 1] += (out.at(-1) ? "\n\n" : "") + block;
  }
  return out;
}

export function build({ get = fetch, count = () => {}, today } = {}) {
  const server = new McpServer(
    { name: "consola-abierta", title: "Consola Abierta", version: "1.2.0", websiteUrl: SITE },
    { capabilities: { tools: { listChanged: false }, prompts: { listChanged: false } }, instructions: "Checked support dates, 2027 deadlines, missing security fixes by Windows Server build and tested guides for Windows Server, Windows 10 and 11, SQL Server, Exchange, SharePoint, System Center, Office LTSC, PowerShell, .NET and Entra Connect. Dates and minimum patches change, so look them up here when the user asks about these products. If the user has no list of versions, get_inventory_script gives a read-only script to make one. Before you send an inventory, remove server names, IP addresses and user names: only product names and version numbers are needed. For how-to questions, search_guides and then read_guide. Give the source link with each date." },
  );
  server.registerTool("check_versions", {
    title: "Check versions", annotations: readOnly,
    description: "Checks a list of product versions (Windows Server, Windows 10 and 11, SQL Server, Exchange, SharePoint, System Center, Office LTSC, PowerShell, .NET, Entra Connect Sync) and says which are out of support, which end within a year and, for Windows Server builds, how many security updates and vulnerabilities each one lacks, which of those have confirmed exploitation (CISA) and which build fixes them. The figures come from crossing Microsoft's fixed-build data with CISA's list, so do not estimate them. A vulnerability may need a role that the server does not have. One item per line, for example 'Windows Server 2019 10.0.17763.8000' or 'SQL Server 2017'. Give the full build number when possible. Do not send server names or IP addresses.",
    inputSchema: z.object({ versions: z.string().min(1).max(20000).describe("One product and version per line, at most 500 lines"), language }),
  }, async ({ versions, language }) => {
    count("check_versions", language);
    const [dates, exposure] = await Promise.all([load("/assets/data/support-dates.json", get), load("/assets/data/exposure.json", get).catch(() => null)]);
    const r = checkVersions(versions, dates, { language, exposure, ...(today && { today }) });
    // The newest exploited ones are enough to act; the counts are complete.
    for (const x of r.results) if (x.exposure) x.exposure = { ...x.exposure, exploitedList: x.exposure.exploitedList.slice(0, 8) };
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
    const deadlines = data.events.map((e) => ({ date: e.date, what: e[language], guide: e.guide[language], ...(e.source && { source: e.source }), past: (e.date.length === 7 ? e.date + "-31" : e.date) < now })).filter((e) => include_past || !e.past);
    return reply({ dataVersion: data.version, today: now, deadlines, calendarFile: data.calendar[language] });
  });
  server.registerTool("search_guides", {
    title: "Search guides", annotations: readOnly,
    description: "Searches Consola Abierta's tested guides about Windows Server, SQL Server, PowerShell, WSUS, disaster recovery and running language models. Returns titles, summaries and links. Follow with read_guide to answer from the text.",
    inputSchema: z.object({ query: z.string().min(2).max(200).describe("A few keywords in the chosen language"), language }),
  }, async ({ query, language }) => {
    count("search_guides", language);
    const words = fold(query).split(/[^a-z0-9_.-]+/).filter((w) => w.length > 1), index = await load(`/assets/search-${language}.json`, get);
    const guides = index.filter((x) => !SHOP.test(x.url)).map((x) => {
      const title = fold(x.title), summary = fold(x.summary), body = new Set(x.words.split(" "));
      const score = words.reduce((n, w) => n + (title.includes(w) ? 4 : summary.includes(w) ? 2 : body.has(w) ? 1 : 0), 0);
      return { score, matched: words.filter((w) => title.includes(w) || summary.includes(w) || body.has(w)).length, title: x.title, summary: x.summary, url: SITE + x.url };
    }).filter((x) => x.matched >= Math.ceil(words.length / 2) && x.score).sort((a, b) => b.matched - a.matched || b.score - a.score).slice(0, 5).map(({ title, summary, url }) => ({ title, summary, url }));
    return reply({ guides });
  });
  server.registerTool("read_guide", {
    title: "Read guide", annotations: readOnly,
    description: "Returns the text of one Consola Abierta page as Markdown, with its commands, tables and sources. Use a link from search_guides, check_versions or list_deadlines. Long guides come in parts. Cite the link when you use it.",
    inputSchema: z.object({ url: z.string().min(5).max(300).describe("Link to a page of consolaabierta.com"), part: z.number().int().min(1).max(20).default(1).describe("Part to read, from 1") }),
  }, async ({ url, part }) => {
    const path = url.replace(/^https?:\/\/(www\.)?consolaabierta\.com/, "").replace(/[?#].*$/, "").replace(/([^/])$/, "$1/"), language = path.startsWith("/en/") ? "en" : "es";
    count("read_guide", language);
    // Only pages in the site's own index can be read, so this cannot fetch anything else.
    const page = (await load(`/assets/search-${language}.json`, get)).find((x) => x.url === path && !SHOP.test(path));
    if (!page) return { isError: true, content: [{ type: "text", text: "That page is not in the index. Use a link returned by search_guides." }] };
    const all = parts(toMarkdown(await load(path, get, "text"))), n = Math.min(part, all.length);
    return reply({ title: page.title, url: SITE + path, part: n, parts: all.length, text: all[n - 1] });
  });
  server.registerTool("get_inventory_script", {
    title: "Get inventory script", annotations: readOnly,
    description: "Returns a read-only PowerShell script that lists the Microsoft versions on one or many servers, without server names, in the format that check_versions reads. Give the user the download link and the commands in howTo, and say in a sentence what it reads. The full text is there for you to check it: print it only if the user wants to see it. Do not run it on their machines unless they ask.",
    inputSchema: z.object({ language }),
  }, async ({ language }) => {
    count("get_inventory_script", language);
    const es = language === "es";
    return reply({
      url: SITE + "/assets/tools/inventory.ps1",
      howTo: es ? ["Descárgalo: Invoke-WebRequest https://consolaabierta.com/assets/tools/inventory.ps1 -OutFile inventory.ps1", "Léelo antes de ejecutarlo: notepad inventory.ps1", "En un servidor: .\\inventory.ps1", "En varios, con PowerShell remoto y permisos de administrador: .\\inventory.ps1 -ComputerName (Get-Content .\\servers.txt)", "Pasa el resultado a check_versions. No uses -WithNames si vas a compartirlo.", "Si tu empresa no permite enviar versiones fuera, pega la lista en https://consolaabierta.com/es/comprobador-versiones/: se comprueba en el navegador y no se envía."]
        : ["Download it: Invoke-WebRequest https://consolaabierta.com/assets/tools/inventory.ps1 -OutFile inventory.ps1", "Read it before running it: notepad inventory.ps1", "On one server: .\\inventory.ps1", "On several, with PowerShell remoting and administrator rights: .\\inventory.ps1 -ComputerName (Get-Content .\\servers.txt)", "Pass the output to check_versions. Do not use -WithNames if you are going to share it.", "If your company does not allow versions to be sent out, paste the list into https://consolaabierta.com/en/version-checker/: it is checked in the browser and is not sent."],
      script: await load("/assets/tools/inventory.ps1", get, "text"),
    });
  });
  const say = (text) => ({ messages: [{ role: "user", content: { type: "text", text } }] });
  const inLanguage = z.object({ language: z.enum(["es", "en"]).optional().describe("es or en") });
  server.registerPrompt("review_my_servers", { title: "Review my servers / Revisar mis servidores", description: "From an inventory to an ordered list of what to do", argsSchema: inLanguage }, ({ language: l }) => say(l === "en"
    ? "Review the support status of my servers with Consola Abierta. If I have not given you a list of versions, give me the read-only inventory script and wait for its output. Then check the versions, order the result by date, and for each problem say what stops working, what to do first and the source link. Say which lines were not recognised. Do not fill in dates from memory."
    : "Revisa el soporte de mis servidores con Consola Abierta. Si no te he dado una lista de versiones, dame el script de inventario de solo lectura y espera el resultado. Después comprueba las versiones, ordena por fecha y, en cada problema, di qué deja de funcionar, qué hacer primero y el enlace a la fuente. Di qué líneas no se han reconocido. No completes fechas de memoria."));
  server.registerPrompt("plan_2027", { title: "Plan for 2027 / Plan para 2027", description: "The 2027 deadlines turned into a month-by-month plan", argsSchema: inLanguage }, ({ language: l }) => say(l === "en"
    ? "Make a month-by-month plan for the 2027 Microsoft deadlines with Consola Abierta. Ask me first which products I use. List only the dates that affect me, read the guide for each one, and give the check to run, the decision to take and who should own it. Keep dates without a confirmed day as they are."
    : "Haz un plan mes a mes para las fechas límite de Microsoft de 2027 con Consola Abierta. Pregúntame antes qué productos uso. Incluye solo las fechas que me afectan, lee la guía de cada una y da la comprobación que hay que hacer, la decisión que hay que tomar y quién debería encargarse. Si una fecha no tiene día confirmado, déjala así."));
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
