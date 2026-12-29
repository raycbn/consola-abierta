// The version checker page, in both languages. Everything runs in the browser: the list is never sent.
import { checkVersions, MAX_LINES } from "./check-versions.js";
import { calendarOf, compareInventories, patchOrder, readXlsx, serverOf, whatIf } from "./inventory-tools.js";

const T = {
  es: {
    title: "Resultado", empty: "Pega al menos una línea.", fail: "No se han podido cargar las fechas. Recarga la página.", badFile: "No se ha podido leer el archivo. Prueba a guardarlo como CSV.",
    sum: "Sin soporte: {e}. Con fallos explotados sin parchear: {p}. Terminan en menos de un año: {s}. Con soporte más tiempo: {o}. Fechas revisadas el {v}.", cols: ["Estado", "Producto", "Qué significa"], expired: "Sin soporte", patch: "Faltan parches", soon: "Menos de un año", ok: "Con soporte",
    guide: "Ver la guía", flaws: "Fallos explotados que le faltan ({n})", fixed: "corregido en", unknown: "No reconocido", unknownText: "Estas líneas no tienen un producto o una versión que sepamos comprobar. No significa que estén bien.", skipped: "Se han quedado fuera {n} líneas: el máximo es {m}.",
    watch: "Avísame si esto cambia", watchUrl: "/es/vigilancia/", print: "Imprimir o guardar en PDF", csv: "Descargar en CSV", ics: "Fechas para mi calendario",
    sim: "¿Cuánto mejoras si parcheas unos pocos?", simLabel: "Servidores que parcheas, empezando por el más urgente: {n} de {t}", simText: "Pasas de {a} fallos explotados pendientes a {b}, sumando servidores. Servidores con alguno: de {c} a {d}.", simList: "Los primeros:",
    pre: "Así empezaría tu informe", preHead: "Informe de exposición de Windows Server", preLead: "A {x} de {t} servidores les falta corregir fallos con explotación confirmada. En total son {d} fallos distintos.", preOrder: ["Servidor", "Explotados", "Fallos sin corregir", "Instalar"], preMore: "Y {n} más.",
    preText: "Está calculado aquí, con tu lista. El informe completo lee los servidores por ti, detalla cada fallo, se compara con el mes anterior y sale en PDF con tu logotipo.", preButton: "Ver el informe completo · 49 €", preUrl: "/es/informe-exposicion/", line: "Línea {n}",
    cmpEmpty: "Pega la lista anterior aquí y la actual arriba.", cmpSum: "Fallos explotados pendientes, sumando servidores: antes {a}, ahora {b}.", better: "Han mejorado", worse: "Han empeorado", added: "Nuevos en la lista", gone: "Ya no están", same: "Sin cambios: {n}.", unnamed: "Líneas sin nombre de servidor, que solo cuentan en el total: {n}.", none: "Ninguno.", flawsShort: "{a} → {b} explotados",
    example: "SRV-APP01, Windows Server 2016, 14393.9200\nSRV-FILE01, Windows Server 2019, 17763.9625\nSRV-WEB01, Windows Server 2025\nSRV-WEB02, Windows Server 2022, 20348.4830\nSRV-DB01, SQL Server 2017\nSRV-DB02, SQL Server 16.0.4210.1\nSRV-AUTO01, PowerShell 7.4.12\nSRV-SYNC01, Entra Connect Sync 2.5.76.0", file: "versiones",
  },
  en: {
    title: "Result", empty: "Paste at least one line.", fail: "The dates could not be loaded. Reload the page.", badFile: "The file could not be read. Try saving it as CSV.",
    sum: "Out of support: {e}. With unpatched exploited flaws: {p}. Ending within a year: {s}. Supported for longer: {o}. Dates checked on {v}.", cols: ["Status", "Product", "What it means"], expired: "Out of support", patch: "Patches missing", soon: "Within a year", ok: "Supported",
    guide: "See the guide", flaws: "Exploited flaws it lacks ({n})", fixed: "fixed in", unknown: "Not recognised", unknownText: "These lines have no product or version that we can check. It does not mean that they are fine.", skipped: "{n} lines were left out: the maximum is {m}.",
    watch: "Tell me if this changes", watchUrl: "/en/watch/", print: "Print or save as PDF", csv: "Download as CSV", ics: "Dates for my calendar",
    sim: "How much better if you patch just a few?", simLabel: "Servers you patch, starting with the most urgent: {n} of {t}", simText: "You go from {a} exploited flaws pending to {b}, adding up servers. Servers with at least one: from {c} to {d}.", simList: "The first ones:",
    pre: "How your report would start", preHead: "Windows Server exposure report", preLead: "{x} of {t} servers lack the fix for flaws with confirmed exploitation. There are {d} different flaws in total.", preOrder: ["Server", "Exploited", "Flaws not fixed", "Install"], preMore: "And {n} more.",
    preText: "Calculated here, with your list. The full report reads the servers for you, details every flaw, compares itself with last month and comes as a PDF with your logo.", preButton: "See the full report · €49", preUrl: "/en/exposure-report/", line: "Line {n}",
    cmpEmpty: "Paste the earlier list here and the current one above.", cmpSum: "Exploited flaws pending, adding up servers: {a} before, {b} now.", better: "Improved", worse: "Got worse", added: "New on the list", gone: "No longer there", same: "No change: {n}.", unnamed: "Lines without a server name, which only count in the total: {n}.", none: "None.", flawsShort: "{a} → {b} exploited",
    example: "SRV-APP01, Windows Server 2016, 14393.9200\nSRV-FILE01, Windows Server 2019, 17763.9625\nSRV-WEB01, Windows Server 2025\nSRV-WEB02, Windows Server 2022, 20348.4830\nSRV-DB01, SQL Server 2017\nSRV-DB02, SQL Server 16.0.4210.1\nSRV-AUTO01, PowerShell 7.4.12\nSRV-SYNC01, Entra Connect Sync 2.5.76.0", file: "versions",
  },
};
const lang = document.documentElement.lang === "en" ? "en" : "es", L = T[lang], $ = (id) => document.getElementById(id), box = $("versions"), out = $("result");
const put = (t, o) => t.replace(/\{(\w)\}/g, (_, k) => (typeof o[k] === "number" ? o[k].toLocaleString(lang) : o[k]));
const el = (tag, text, cls) => { const x = document.createElement(tag); if (text !== undefined && text !== "") x.textContent = text; if (cls) x.className = cls; return x; };
const link = (text, href, cls) => { const a = el("a", text, cls); a.href = href; return a; };
function table(cols, rows, cls = "data-table wrap-cells") {
  const wrap = el("div", "", "table-wrap"), t = el("table", "", cls), head = el("tr"), th = el("thead"), body = el("tbody");
  for (const c of cols) { const h = el("th", c); h.scope = "col"; head.append(h); }
  for (const cells of rows) { const tr = el("tr"); for (const c of cells) { const td = el("td"); td.append(...[c].flat()); tr.append(td); } body.append(tr); }
  th.append(head); t.append(th, body); wrap.append(t); return wrap;
}
function save(name, type, text) {
  const a = link("", URL.createObjectURL(new Blob([text], { type }))); a.download = name; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
const button = (text, run) => { const b = el("button", text, "text-button"); b.type = "button"; b.addEventListener("click", run); return b; };
// A cell that starts like a formula would run in a spreadsheet.
const cell = (v) => { const s = String(v ?? ""); return `"${(/^[=+\-@\t\r]/.test(s) ? "'" + s : s).replace(/"/g, '""')}"`; };

let data, exposure;
async function load() {
  data ||= await fetch("/assets/data/support-dates.json").then((r) => { if (!r.ok) throw 0; return r.json(); });
  exposure ??= await fetch("/assets/data/exposure.json").then((x) => (x.ok ? x.json() : null)).catch(() => null);
}

function simulator(results) {
  const t = whatIf(results, 0);
  if (t.servers < 2 || !t.before.exploited) return [];
  const box = el("div", "", "no-print"), label = el("label"), range = el("input"), text = el("p"), list = el("p", "", "page-end"), order = patchOrder(results);
  range.type = "range"; range.min = 0; range.max = t.servers; range.value = Math.min(3, t.servers); range.id = "what-if"; label.htmlFor = "what-if"; text.setAttribute("aria-live", "polite");
  const show = () => {
    const w = whatIf(results, Number(range.value));
    label.textContent = put(L.simLabel, { n: w.patched, t: w.servers }); text.textContent = put(L.simText, { a: w.before.exploited, b: w.after.exploited, c: w.before.servers, d: w.after.servers });
    list.textContent = w.patched ? `${L.simList} ${order.slice(0, Math.min(w.patched, 10)).map((r) => serverOf(r.line) || r.item).join(", ")}${w.patched > 10 ? "…" : "."}` : "";
  };
  range.addEventListener("input", show); show();
  box.append(el("h2", L.sim), label, range, text, list); return [box];
}

function preview(results) {
  const servers = results.filter((r) => r.exposure), risky = servers.filter((r) => r.exposure.exploited);
  if (!risky.length) return [];
  const different = new Set(risky.flatMap((r) => r.exposure.exploitedList.map((x) => x.cve))).size, order = patchOrder(results), f = (v) => v.toLocaleString(lang);
  const card = el("div", "", "report-preview"), names = order.slice(0, 3).map((r) => [serverOf(r.line) ? [el("strong", serverOf(r.line)), el("br"), el("span", `${r.product} ${r.version || ""}`)] : [el("strong", r.product), el("br"), el("span", r.version || "")], f(r.exposure.exploited), f(r.exposure.vulnerabilities), [r.exposure.latestKb, el("br"), r.exposure.latest]]);
  card.append(el("h3", L.preHead), el("p", new Date().toLocaleDateString(lang === "es" ? "es-ES" : "en-GB", { dateStyle: "long" })), el("p", put(L.preLead, { x: risky.length, t: servers.length, d: different })), table(L.preOrder, names, "data-table"));
  if (order.length > 3) card.append(el("p", put(L.preMore, { n: order.length - 3 }), "page-end"));
  const box = el("div", "", "no-print"); box.append(el("h2", L.pre), card, el("p", L.preText), link(L.preButton, L.preUrl, "action-button")); return [box];
}

async function run() {
  if (!box.value.trim()) { out.replaceChildren(el("p", L.empty)); return; }
  try { await load(); } catch { out.replaceChildren(el("p", L.fail)); return; }
  const lines = box.value.split(/\r?\n/), header = !/\d/.test(lines[0]) && /server|servidor|name|nombre|equipo/i.test(lines[0]) && /[,;\t]/.test(lines[0]) && !/windows|sql/i.test(lines[0]);
  const r = checkVersions((header ? lines.slice(1) : lines).join("\n"), data, { language: lang, exposure }), parts = [el("h2", L.title), el("p", put(L.sum, { e: r.counts.expired, p: r.counts.patch, s: r.counts.soon, o: r.counts.ok, v: r.dataVersion }))];
  if (r.results.length) {
    const watch = link(L.watch, L.watchUrl, "action-button"), actions = el("div", "", "version-actions no-print"), ics = calendarOf(r.results, { language: lang });
    watch.addEventListener("click", () => { try { sessionStorage.setItem("ca-list", [...new Set(r.results.map((x) => x.item))].slice(0, 60).join("\n")); } catch {} });
    actions.append(watch, button(L.print, () => { const t = document.title; document.title = `${L.preHead} ${new Date().toISOString().slice(0, 10)}`; document.body.classList.add("only-result"); print(); document.body.classList.remove("only-result"); document.title = t; }),
      button(L.csv, () => save(`${L.file}.csv`, "text/csv", "\ufeff" + [["line", "product", "version", "status", "date", "missing_fixes", "exploited", "ransomware", "install", "notes"], ...r.results.map((x) => [x.line, x.product, x.version, L[x.status], x.date, x.exposure?.vulnerabilities, x.exposure?.exploited, x.exposure?.ransomware, x.exposure?.missingUpdates ? x.exposure.latestKb : "", x.notes.join(". ")])].map((row) => row.map(cell).join(",")).join("\r\n"))));
    if (ics) actions.append(button(L.ics, () => save(`${L.file}.ics`, "text/calendar", ics)));
    parts.push(actions, table(L.cols, r.results.map((x) => {
      const why = [el("span", x.notes.join(". ") + ". "), link(L.guide, new URL(x.guide).pathname)];
      if (x.exposure?.exploited) {
        const d = el("details"), ul = el("ul"); d.append(el("summary", put(L.flaws, { n: x.exposure.exploited })));
        for (const c of x.exposure.exploitedList.slice(0, 12)) { const li = el("li"); li.append(link(c.cve, c.link), ` · ${c.name}${c.ransomware ? " · ransomware" : ""} · ${L.fixed} ${c.fixedIn}`); ul.append(li); }
        d.append(ul); why.push(d);
      }
      return [el("span", L[x.status], "support-state " + { expired: "out", patch: "out", soon: "soon", ok: "ok" }[x.status]), [el("strong", x.product), el("br"), el("span", x.line)], why];
    })), ...simulator(r.results), ...preview(r.results));
  }
  if (r.notRecognised.length) { const ul = el("ul"); r.notRecognised.slice(0, 50).forEach((x) => ul.append(el("li", x))); parts.push(el("h3", L.unknown), el("p", L.unknownText), ul); }
  if (r.skippedLines) parts.push(el("p", put(L.skipped, { n: r.skippedLines, m: MAX_LINES })));
  out.replaceChildren(...parts); out.focus(); window.caCount?.("uso");
}

async function compare() {
  const old = $("earlier"), target = $("compared");
  if (!old.value.trim() || !box.value.trim()) { target.replaceChildren(el("p", L.cmpEmpty)); return; }
  try { await load(); } catch { target.replaceChildren(el("p", L.fail)); return; }
  const c = compareInventories(old.value, box.value, data, { language: lang, exposure });
  const list = (title, rows, text) => { const ul = el("ul"); rows.slice(0, 60).forEach((r) => { const li = el("li"); li.append(el("strong", r.server), ": " + text(r)); ul.append(li); }); return [el("h4", `${title}: ${rows.length}`), rows.length ? ul : el("p", L.none)]; };
  const move = (r) => `${r.before} → ${r.now}${r.exploitedBefore || r.exploitedNow ? ` (${put(L.flawsShort, { a: r.exploitedBefore, b: r.exploitedNow })})` : ""}`;
  target.replaceChildren(el("p", put(L.cmpSum, { a: c.before.exploitedFlaws, b: c.after.exploitedFlaws })), ...list(L.better, c.better, move), ...list(L.worse, c.worse, move), ...list(L.added, c.added, (r) => r.now), ...list(L.gone, c.gone, (r) => r.before), el("p", put(L.same, { n: c.same }) + (c.unnamed ? " " + put(L.unnamed, { n: c.unnamed }) : "")));
  target.focus(); window.caCount?.("uso");
}

const opener = (input, area, then) => input.addEventListener("change", async () => {
  const f = input.files[0];
  if (!f || f.size > 5e6) return;
  try { area.value = /\.xlsx$/i.test(f.name) ? await readXlsx(await f.arrayBuffer()) : await f.text(); then(); } catch { out.replaceChildren(el("p", L.badFile)); out.focus(); }
  input.value = "";
});
$("check").addEventListener("submit", (e) => { e.preventDefault(); run(); });
$("sample").addEventListener("click", () => { box.value = L.example; run(); });
$("compare").addEventListener("submit", (e) => { e.preventDefault(); compare(); });
opener($("file"), box, run); opener($("file-earlier"), $("earlier"), compare);
