// Read-only MCP server. It stores nothing that it receives: only a daily total per tool.
import { createMcpHandler, McpServer } from "@modelcontextprotocol/server";
import * as z from "zod";
import { checkVersions } from "./check-versions.js";
import { compareInventories, patchOrder } from "./inventory-tools.js";
import { changePlan, explainUpdate, latestPatches, lookupFix } from "./patch-data.js";
import { reviewScript } from "./review-script.js";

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
// Ready to paste: the source and the day of the data.
const cited = (value, language, date, path) => ({ ...value, cite: { text: language === "es" ? `Consola Abierta, con datos de Microsoft y CISA del ${date}` : `Consola Abierta, with Microsoft and CISA data from ${date}`, url: SITE + path, dataDate: date } });
const reply = (value) => ({ content: [{ type: "text", text: JSON.stringify(value) }], structuredContent: value });

// The site also has a shop. The connector is for information, so it leaves out the shop pages and the boxes that point to them.
const SHOP = /\/(?:tienda|shop|informe-exposicion|exposure-report|revision-2027|2027-review|comprobador-wsus|wsus-migration-checker|kit-dr-verificable|verifiable-dr-kit|kit-salida-windows-server-2016|windows-server-2016-exit-kit|kit-clientes-antiguos|old-clients-kit|condiciones-venta|terms-of-sale|para-consultores|for-consultants|vigilancia-pro|watch-pro)\//;
const plain = (s) => s.replace(/<[^>]+>/g, "").replace(/&nbsp;/g, " ").replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&quot;/g, '"').replace(/&#(\d+);/g, (_, n) => String.fromCodePoint(n)).replace(/&#x([\da-f]+);/gi, (_, n) => String.fromCodePoint(parseInt(n, 16))).replace(/&amp;/g, "&");
// Turns one of this site's own pages into Markdown, so the assistant reads the text and not the layout.
export function toMarkdown(page) {
  const code = [];
  let s = (page.match(/<article class="article-body"[\s\S]*?<\/article>/) || page.match(/<div class="page-body">[\s\S]*?<\/main>/) || page.match(/<main[\s\S]*?<\/main>/) || [""])[0];
  s = s.replace(/<!--offer-->[\s\S]*?<!--\/offer-->/g, "").replace(/<(script|style|svg|nav|form|button)\b[\s\S]*?<\/\1>/g, "").replace(/<div class="callout">(?:(?!<\/div>)[\s\S])*<\/div>/g, (box) => (SHOP.test(box) ? "" : box)).replace(/<a class="start-card"[^>]*>[\s\S]*?<\/a>/g, (card) => (SHOP.test(card) ? "" : card)).replace(/<section class="article-continuity"[\s\S]*?<\/section>/g, "");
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
    { name: "consola-abierta", title: "Consola Abierta", version: "1.5.0", websiteUrl: SITE },
    { capabilities: { tools: { listChanged: false }, prompts: { listChanged: false } }, instructions: "Checked support dates, 2027 deadlines, missing security fixes by Windows Server build and tested guides for Windows Server, Windows 10 and 11, SQL Server, Exchange, SharePoint, System Center, Office LTSC, PowerShell, .NET and Entra Connect. Dates and minimum patches change, so look them up here when the user asks about these products. For 'what do I install this month', use latest_patches; for a KB or CVE number, lookup_fix, and explain_update for what a KB changes and what to test; to turn a list into waves, plan_patching; for the change request, change_plan; before the user runs a script, review_script. If the user has no list of versions, get_inventory_script gives a read-only script to make one. Before you send an inventory, remove server names, IP addresses and user names: only product names and version numbers are needed. For how-to questions, search_guides and then read_guide. Give the source link with each date: most answers carry a ready-made cite field." },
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
    if (r.notRecognised?.length) count("check_versions_unknown", language);
    return reply(cited(r, language, exposure?.version || dates.version, language === "es" ? "/es/comprobador-versiones/" : "/en/version-checker/"));
  });
  server.registerTool("plan_patching", {
    title: "Plan patching", annotations: readOnly,
    description: "Turns a list of Windows Server builds into an ordered patching plan: which go first (flaws used in ransomware, then exploited flaws, then the rest), what to install on each, and how many exploited flaws remain after each step. The figures are calculated, so do not estimate them. Domain controllers, clusters and maintenance windows are not visible here: ask the user before setting dates. One item per line, with the full build number; '3 x Windows Server 2019 17763.8000' counts three machines. Labels such as 'A' or 'web tier' are fine; do not send server names or IP addresses.",
    inputSchema: z.object({ versions: z.string().min(1).max(20000).describe("One server per line, at most 500 lines"), language }),
  }, async ({ versions, language }) => {
    count("plan_patching", language);
    const [dates, exposure] = await Promise.all([load("/assets/data/support-dates.json", get), load("/assets/data/exposure.json", get)]);
    const r = checkVersions(versions, dates, { language, exposure, ...(today && { today }) }), order = patchOrder(r.results), times = (x) => Math.max(1, Number(/^\s*(\d{1,4})\s*x\s/i.exec(x.line)?.[1] || 1));
    const total = order.reduce((n, x) => n + x.exposure.exploited * times(x), 0);
    let left = total;
    const steps = order.map((x, i) => ({ step: i + 1, item: x.line, product: x.product, machines: times(x), install: x.exposure.latestKb, build: x.exposure.latest, exploited: x.exposure.exploited, ransomware: x.exposure.ransomware, vulnerabilities: x.exposure.vulnerabilities, nextDate: x.date, exploitedFlawsLeftAfterThisStep: (left -= x.exposure.exploited * times(x)) }));
    const servers = r.results.filter((x) => /^Windows Server/.test(x.product));
    return reply({ dataVersion: exposure.version, today: r.today, exploitedFlawsNow: total, countedAs: "exploited flaws added up over machines", steps, upToDate: servers.filter((x) => x.exposure && !x.exposure.missingUpdates).map((x) => x.line), needFullBuildNumber: servers.filter((x) => !x.exposure && x.status !== "expired").map((x) => x.line), outOfSupport: servers.filter((x) => x.status === "expired").map((x) => x.line), notRecognised: r.notRecognised, monthlyPage: `${SITE}/${language === "es" ? "es/parches-windows-server" : "en/windows-server-patches"}/` });
  });
  server.registerTool("compare_inventories", {
    title: "Compare inventories", annotations: readOnly,
    description: "Compares two lists of versions of the same machines and says which improved, which got worse, which are new and which are gone, with the exploited flaws before and after. Each line needs a label first, the same in both lists, for example 'web-1, Windows Server 2022, 20348.4830'. Use invented labels instead of real server names.",
    inputSchema: z.object({ before: z.string().min(1).max(20000).describe("The earlier list"), after: z.string().min(1).max(20000).describe("The current list"), language }),
  }, async ({ before, after, language }) => {
    count("compare_inventories", language);
    const [dates, exposure] = await Promise.all([load("/assets/data/support-dates.json", get), load("/assets/data/exposure.json", get)]);
    return reply({ dataVersion: exposure.version, countedAs: "exploited flaws added up over machines", ...compareInventories(before, after, dates, { language, exposure, ...(today && { today }) }) });
  });
  // What happened when we installed the update on a test server with a domain. Missing file or missing KB: nothing to add.
  const ourTests = async (language) => {
    const { results } = await load("/assets/data/patch-tests.json", get).catch(() => ({ results: [] }));
    return (kb) => { const x = results.find((y) => y.kb === kb); return x && { ourTest: { verdict: { ok: "install it", look: "look first", bad: "wait" }[x.verdict], summary: x[language], tested: x.tested, limits: "One small virtual server with a domain. It does not cover the user's applications or hardware.", page: SITE + x[`url_${language}`] } }; };
  };
  server.registerTool("latest_patches", {
    title: "Latest patches", annotations: readOnly,
    description: "Says which security update to install now on Windows Server, Windows 11, SQL Server (CU and GDR branches) and Exchange Server, with its build, date and the exploited vulnerabilities it fixes. For Windows Server, ourTest says what happened when we installed it on a test server. Read daily from Microsoft and CISA. Use it for 'what do I install this month' or 'what is the latest build of'.",
    inputSchema: z.object({ product: z.enum(["windows-server", "windows-11", "sql-server", "exchange", "all"]).default("windows-server"), language }),
  }, async ({ product, language }) => {
    count("latest_patches", language);
    const [exposure, patches, tested] = await Promise.all([load("/assets/data/exposure.json", get), load("/assets/data/patches.json", get), ourTests(language)]);
    const page = { "windows-server": ["es/parches-windows-server", "en/windows-server-patches"], "windows-11": ["es/parches-windows-11", "en/windows-11-patches"], "sql-server": ["es/parches-sql-server", "en/sql-server-patches"], exchange: ["es/parches-exchange-server", "en/exchange-server-patches"], all: ["es/parches-windows-server", "en/windows-server-patches"] }[product][language === "es" ? 0 : 1];
    return reply(cited({ dataVersion: exposure.version, updates: latestPatches(product, exposure, patches).map((x) => ({ ...x, ...tested(x.install) })), page: `${SITE}/${page}/` }, language, exposure.version, `/${page}/`));
  });
  server.registerTool("lookup_fix", {
    title: "Look up a KB or CVE", annotations: readOnly,
    description: "For a KB number: which product and build it is, its date, and whether a newer update supersedes it. For a CVE: from which Windows Server build it is fixed, and whether CISA confirms exploitation. Covers Windows Server 2016-2025 since June 2021, and Windows 11, SQL Server and Exchange since October 2025. If it is not found, say so: it may still exist.",
    inputSchema: z.object({ id: z.string().min(4).max(40).describe("For example KB5143584 or CVE-2026-105519"), language }),
  }, async ({ id, language }) => {
    count("lookup_fix", language);
    const [exposure, patches, fixes] = await Promise.all([load("/assets/data/exposure.json", get), load("/assets/data/patches.json", get), load("/assets/data/fixes.json", get)]);
    const r = lookupFix(id, exposure, patches, fixes);
    if (!r.found) count("lookup_fix_none", language);
    const path = `/${language === "es" ? "es/buscador-kb-cve" : "en/kb-cve-lookup"}/#${encodeURIComponent(id.trim())}`;
    return reply(cited({ dataVersion: exposure.version, ...r, page: SITE + path }, language, exposure.version, path));
  });
  const patchFiles = () => Promise.all(["exposure", "patches", "fixes", "details", "component-tests"].map((f) => load(`/assets/data/${f}.json`, get)));
  server.registerTool("explain_update", {
    title: "Explain an update", annotations: readOnly,
    description: "Explains a Windows Server KB beyond its title: how many flaws it fixes by type, which are exploited, which can be reached over the network without an account, which components it touches the most and therefore what to test after installing, how to check that it is in and how to remove it. For the latest updates, ourTest says what happened when we installed and removed it on a test server. Use it for 'what does KB… do', 'is it safe to install' or 'what do I test after'. The breakdown exists for Windows Server updates since July 2026. Known issues are only on Microsoft's page: link it, do not guess them.",
    inputSchema: z.object({ kb: z.string().min(6).max(20).describe("For example KB5134635"), language }),
  }, async ({ kb, language }) => {
    count("explain_update", language);
    const [exposure, patches, fixes, details, tests] = await patchFiles(), r = explainUpdate(kb, exposure, patches, fixes, details, tests.tests, language), tested = await ourTests(language);
    if (!r.found) count("explain_update_none", language);
    const own = r.exploited && r.updates?.[0]?.date >= "2026-10-01" && r.byType, path = own ? `/${language}/kb/${r.id.toLowerCase()}/` : `/${language === "es" ? "es/buscador-kb-cve" : "en/kb-cve-lookup"}/#${encodeURIComponent(kb.trim())}`;
    return reply(cited({ dataVersion: exposure.version, ...r, ...tested(r.id), page: SITE + path }, language, exposure.version, path));
  });
  server.registerTool("change_plan", {
    title: "Change plan", annotations: readOnly,
    description: "Gives the facts for a change request to install the latest security update on Windows Server: update and target build per version, exploited flaws it closes, checks before and after with their commands, what to test, how to go back, when to stop, and the questions only the user can answer. Write the document from it, in the user's format, and leave unanswered points as pending. To decide the order of many servers use plan_patching first.",
    inputSchema: z.object({ versions: z.array(z.enum(["2016", "2019", "2022", "2025"])).min(1).max(4).describe("Windows Server versions in the change"), language }),
  }, async ({ versions, language }) => {
    count("change_plan", language);
    const [exposure, , fixes, details, tests] = await patchFiles(), page = `/${language === "es" ? "es/parches-windows-server" : "en/windows-server-patches"}/`;
    return reply(cited({ dataVersion: exposure.version, ...changePlan([...new Set(versions)].sort().map((v) => "ws" + v), exposure, fixes, details, tests.tests, language) }, language, exposure.version, page));
  });
  server.registerTool("review_script", {
    title: "Review a script", annotations: readOnly,
    description: "Looks for problems in a PowerShell, batch or VBScript text before the user runs it: commands that are retired or missing in PowerShell 7 and new Windows versions, dangerous patterns, commands that change the server and silenced errors, each with its lines, what to use instead and the source. It searches the text and does not run it: no findings does not mean it is safe, so also read the script yourself. Remove passwords, server names and addresses before sending it.",
    inputSchema: z.object({ script: z.string().min(3).max(40000), language }),
  }, async ({ script, language }) => {
    count("review_script", language);
    return reply({ ...reviewScript(script, language), limits: language === "es" ? "Busca por texto. No ejecuta el script ni demuestra que sea seguro." : "It searches the text. It does not run the script or prove that it is safe.", page: `${SITE}/${language === "es" ? "es/revisar-script-powershell" : "en/review-powershell-script"}/` });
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
    return reply(cited({ dataVersion: data.version, today: now, deadlines, calendarFile: data.calendar[language] }, language, data.version, language === "es" ? "/es/analisis/fechas-limite-microsoft-2027/" : "/en/analysis/microsoft-deadlines-2027/"));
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
    if (!guides.length) count("search_guides_none", language);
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
      howTo: es ? ["Descárgalo: Invoke-WebRequest https://consolaabierta.com/assets/tools/inventory.ps1 -OutFile inventory.ps1", "Léelo antes de ejecutarlo: notepad inventory.ps1", "En un servidor: .\\inventory.ps1", "En varios, con PowerShell remoto y permisos de administrador: .\\inventory.ps1 -ComputerName (Get-Content .\\servers.txt)", "En todo un dominio: .\\inventory.ps1 -FromActiveDirectory", "Pasa el resultado a check_versions o a plan_patching. No uses -WithNames si vas a compartirlo.", "Si tu empresa no permite enviar versiones fuera, pega la lista en https://consolaabierta.com/es/comprobador-versiones/: se comprueba en el navegador y no se envía."]
        : ["Download it: Invoke-WebRequest https://consolaabierta.com/assets/tools/inventory.ps1 -OutFile inventory.ps1", "Read it before running it: notepad inventory.ps1", "On one server: .\\inventory.ps1", "On several, with PowerShell remoting and administrator rights: .\\inventory.ps1 -ComputerName (Get-Content .\\servers.txt)", "In a whole domain: .\\inventory.ps1 -FromActiveDirectory", "Pass the output to check_versions or plan_patching. Do not use -WithNames if you are going to share it.", "If your company does not allow versions to be sent out, paste the list into https://consolaabierta.com/en/version-checker/: it is checked in the browser and is not sent."],
      script: await load("/assets/tools/inventory.ps1", get, "text"),
    });
  });
  const say = (text) => ({ messages: [{ role: "user", content: { type: "text", text } }] });
  const inLanguage = z.object({ language: z.enum(["es", "en"]).optional().describe("es or en") });
  server.registerPrompt("review_my_servers", { title: "Review my servers / Revisar mis servidores", description: "From an inventory to an ordered list of what to do", argsSchema: inLanguage }, ({ language: l }) => say(l === "en"
    ? "Review the support status of my servers with Consola Abierta. If I have not given you a list of versions, give me the read-only inventory script and wait for its output. Then check the versions, order the result by date, and for each problem say what stops working, what to do first and the source link. Say which lines were not recognised. Do not fill in dates from memory."
    : "Revisa el soporte de mis servidores con Consola Abierta. Si no te he dado una lista de versiones, dame el script de inventario de solo lectura y espera el resultado. Después comprueba las versiones, ordena por fecha y, en cada problema, di qué deja de funcionar, qué hacer primero y el enlace a la fuente. Di qué líneas no se han reconocido. No completes fechas de memoria."));
  server.registerPrompt("plan_this_month", { title: "Plan this month's patches / Plan de parches del mes", description: "Your servers in patching waves", argsSchema: inLanguage }, ({ language: l }) => say(l === "en"
    ? "Plan this month's Windows Server patching with Consola Abierta. If I have not given you the builds, give me the read-only inventory script and wait. Then use plan_patching and group the steps into waves: one test machine per version, exposed or exploited servers, domain controllers one at a time, and the rest. Ask me which ones are domain controllers, clusters or exposed to the internet, and my maintenance windows. For each wave give the update, how to check it and how to go back. Say what the data does not show."
    : "Planifica los parches de Windows Server de este mes con Consola Abierta. Si no te he dado las compilaciones, dame el script de inventario de solo lectura y espera. Después usa plan_patching y agrupa los pasos en tandas: una máquina de prueba por versión, los expuestos o con fallos explotados, los controladores de dominio de uno en uno y el resto. Pregúntame cuáles son controladores, clústeres o están expuestos a internet, y mis ventanas de mantenimiento. En cada tanda da la actualización, cómo comprobarla y cómo volver atrás. Di qué no enseñan los datos."));
  server.registerPrompt("write_change_request", { title: "Write a change request / Escribir la petición de cambio", description: "This month's update as a change request with a way back", argsSchema: inLanguage }, ({ language: l }) => say(l === "en"
    ? "Write the change request to install this month's Windows Server update with Consola Abierta. Ask me which versions, how many servers, the window and who approves. Then use change_plan and write: what changes and why, scope, checks before, steps by waves, tests with an owner, criteria to stop, way back with its measured time, and what is still pending. Do not invent owners, times or results. End with the sources and the date of the data."
    : "Escribe la petición de cambio para instalar la actualización de Windows Server de este mes con Consola Abierta. Pregúntame qué versiones, cuántos servidores, la ventana y quién aprueba. Después usa change_plan y escribe: qué cambia y por qué, alcance, comprobaciones previas, pasos por tandas, pruebas con responsable, cuándo parar, marcha atrás con su tiempo medido y lo que queda pendiente. No inventes responsables, tiempos ni resultados. Termina con las fuentes y la fecha de los datos."));
  server.registerPrompt("plan_2027", { title: "Plan for 2027 / Plan para 2027", description: "The 2027 deadlines turned into a month-by-month plan", argsSchema: inLanguage }, ({ language: l }) => say(l === "en"
    ? "Make a month-by-month plan for the 2027 Microsoft deadlines with Consola Abierta. Ask me first which products I use. List only the dates that affect me, read the guide for each one, and give the check to run, the decision to take and who should own it. Keep dates without a confirmed day as they are."
    : "Haz un plan mes a mes para las fechas límite de Microsoft de 2027 con Consola Abierta. Pregúntame antes qué productos uso. Incluye solo las fechas que me afectan, lee la guía de cada una y da la comprobación que hay que hacer, la decisión que hay que tomar y quién debería encargarse. Si una fecha no tiene día confirmado, déjala así."));
  return server;
}

const cors = { "access-control-allow-origin": "*", "access-control-allow-headers": "content-type, accept, mcp-protocol-version, mcp-method, mcp-name, mcp-session-id, authorization", "access-control-allow-methods": "POST, OPTIONS", "access-control-max-age": "86400" };
const MAX_BODY = 65536;
export function serve(options = {}) {
  const handler = createMcpHandler(() => build(options), { responseMode: "json", maxRequestBodySize: MAX_BODY, maxSubscriptions: 0, logger: { debug() {}, info() {}, warn() {}, error() {}, log() {} } });
  return async (request) => {
    if (request.method === "OPTIONS") return new Response(null, { status: 204, headers: cors });
    // A person who opens the address in a browser gets the page that explains it.
    if (request.method === "GET" && (request.headers.get("accept") || "").includes("text/html")) return new Response(null, { status: 302, headers: { location: SITE + "/en/ai-connector/" } });
    // The host hangs when a large body is refused unread, so it is read here and dropped.
    if (Number(request.headers.get("content-length")) > MAX_BODY) {
      let read = 0;
      for await (const part of request.body || []) if ((read += part.length) > 2e6) break;
      return Response.json({ jsonrpc: "2.0", error: { code: -32000, message: `Too large: the limit is ${MAX_BODY} bytes. Send the inventory in parts, or group equal servers in one line.` }, id: null }, { status: 413, headers: cors });
    }
    const response = await handler.fetch(request), headers = new Headers(response.headers);
    for (const [k, v] of Object.entries(cors)) headers.set(k, v);
    return new Response(response.body, { status: response.status, headers });
  };
}
