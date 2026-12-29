// Pure functions on the result of checkVersions: patching order, what-if, comparison, calendar and spreadsheet reading.
// The page and the AI connector use this same file. Nothing here uses the network.
import { checkVersions } from "./check-versions.js";

const PRODUCT = /windows|server|sql|exchange|sharepoint|powershell|pwsh|\.net|dotnet|entra|azure|office|system center|^\s*\d+(?:\.\d+)*\s*$|^\s*\d+\s*x\s/i;
// The first cell of a row, when it is a name and not a product or a version.
export function serverOf(line) {
  const cells = String(line).split(/[,;\t]/);
  const first = cells[0].trim().replace(/^"|"$/g, "");
  return cells.length > 1 && first && first.length <= 80 && !PRODUCT.test(first) ? first : null;
}

const n = (x) => x || 0;
// Most urgent first: ransomware, then exploited flaws, then everything not fixed.
export const patchOrder = (results) => results.filter((r) => r.exposure && r.exposure.missingUpdates)
  .sort((a, b) => n(b.exposure.ransomware) - n(a.exposure.ransomware) || n(b.exposure.exploited) - n(a.exposure.exploited) || b.exposure.vulnerabilities - a.exposure.vulnerabilities);

// What stays open after patching the first "count" servers of that order. The figures add up servers.
export function whatIf(results, count) {
  const order = patchOrder(results), left = order.slice(count), sum = (list, key) => list.reduce((t, r) => t + n(r.exposure[key]), 0);
  return { servers: order.length, patched: Math.min(count, order.length), before: { servers: order.filter((r) => r.exposure.exploited).length, exploited: sum(order, "exploited") }, after: { servers: left.filter((r) => r.exposure.exploited).length, exploited: sum(left, "exploited") } };
}

const family = (product) => product.replace(/\s*(?:\d|SE\b).*$/, "").trim();
const RANK = { expired: 0, patch: 1, soon: 2, ok: 3 };
export function compareInventories(before, after, data, options = {}) {
  const read = (text) => {
    const checked = checkVersions(text, data, options), rows = new Map();
    let unnamed = 0;
    for (const r of checked.results) { const name = serverOf(r.line); if (name) rows.set(`${name.toLowerCase()}|${family(r.product)}`, { name, ...r }); else unnamed++; }
    return { rows, unnamed, counts: checked.counts, exploited: checked.results.reduce((t, r) => t + n(r.exposure?.exploited), 0) };
  };
  const a = read(before), b = read(after), out = { better: [], worse: [], same: 0, added: [], gone: [], unnamed: a.unnamed + b.unnamed, before: { ...a.counts, exploitedFlaws: a.exploited }, after: { ...b.counts, exploitedFlaws: b.exploited } };
  const brief = (r) => [r.product, r.version].filter(Boolean).join(" · ");
  for (const [key, now] of b.rows) {
    const was = a.rows.get(key);
    if (!was) { out.added.push({ server: now.name, now: brief(now), status: now.status }); continue; }
    const flaws = n(now.exposure?.exploited) - n(was.exposure?.exploited), state = RANK[now.status] - RANK[was.status], fixes = n(now.exposure?.vulnerabilities) - n(was.exposure?.vulnerabilities);
    const row = { server: now.name, before: brief(was), now: brief(now), exploitedBefore: n(was.exposure?.exploited), exploitedNow: n(now.exposure?.exploited), status: now.status };
    if (flaws < 0 || (!flaws && (state > 0 || (!state && fixes < 0)))) out.better.push(row);
    else if (flaws > 0 || state < 0 || fixes > 0) out.worse.push(row);
    else out.same++;
  }
  for (const [key, was] of a.rows) if (!b.rows.has(key)) out.gone.push({ server: was.name, before: brief(was) });
  return out;
}

const CAL = { es: ["Fin de soporte: ", "Equipos o líneas de tu lista: "], en: ["End of support: ", "Machines or lines on your list: "] };
export function calendarOf(results, { language = "es", today = new Date().toISOString().slice(0, 10) } = {}) {
  const [title, detail] = CAL[language] || CAL.es, dates = new Map();
  for (const r of results) if (r.date && r.date >= today) { const key = `${r.date}|${r.product}`; dates.set(key, (dates.get(key) || 0) + 1); }
  const day = (d, add = 0) => new Date(Date.parse(d) + add * 864e5).toISOString().slice(0, 10).replace(/-/g, "");
  const lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Consola Abierta//Support dates//EN", "CALSCALE:GREGORIAN"];
  for (const [key, count] of [...dates].sort()) {
    const [date, product] = key.split("|");
    lines.push("BEGIN:VEVENT", `UID:${day(date)}-${product.replace(/[^a-z0-9]+/gi, "-").toLowerCase()}@consolaabierta.com`, `DTSTAMP:${day(today)}T000000Z`, `DTSTART;VALUE=DATE:${day(date)}`, `DTEND;VALUE=DATE:${day(date, 1)}`, `SUMMARY:${title}${product}`, `DESCRIPTION:${detail}${count}`,
      "BEGIN:VALARM", "ACTION:DISPLAY", `DESCRIPTION:${title}${product}`, "TRIGGER:-P90D", "END:VALARM", "END:VEVENT");
  }
  return dates.size ? [...lines, "END:VCALENDAR", ""].join("\r\n") : null;
}

// First sheet of an .xlsx as comma-separated lines. Enough for an inventory; no formulas, dates or styles.
const LIMIT = 20e6;
async function inflate(bytes) {
  const reader = new Blob([bytes]).stream().pipeThrough(new DecompressionStream("deflate-raw")).getReader(), parts = [];
  for (let size = 0; ;) { const { done, value } = await reader.read(); if (done) break; size += value.length; if (size > LIMIT) { await reader.cancel(); throw new Error("too big"); } parts.push(value); }
  return new Uint8Array(await new Blob(parts).arrayBuffer());
}
export async function readXlsx(buffer) {
  const v = new DataView(buffer), files = new Map(), utf8 = new TextDecoder();
  let end = v.byteLength - 22;
  while (end >= 0 && v.getUint32(end, true) !== 0x06054b50) end--;
  if (end < 0) throw new Error("not a zip");
  for (let i = 0, at = v.getUint32(end + 16, true); i < v.getUint16(end + 10, true); i++) {
    if (v.getUint32(at, true) !== 0x02014b50) break;
    const name = v.getUint16(at + 28, true), extra = v.getUint16(at + 30, true), note = v.getUint16(at + 32, true);
    files.set(utf8.decode(new Uint8Array(buffer, at + 46, name)), { method: v.getUint16(at + 10, true), size: v.getUint32(at + 20, true), at: v.getUint32(at + 42, true) });
    at += 46 + name + extra + note;
  }
  const open = async (name) => {
    const f = files.get(name);
    if (!f) return null;
    const bytes = new Uint8Array(buffer, f.at + 30 + v.getUint16(f.at + 26, true) + v.getUint16(f.at + 28, true), f.size);
    return utf8.decode(f.method === 8 ? await inflate(bytes) : bytes);
  };
  const plain = (xml) => xml.replace(/<rPh\b[\s\S]*?<\/rPh>/g, "").replace(/<[^>]+>/g, "").replace(/&#(x?)([0-9a-f]+);/gi, (_, x, d) => String.fromCodePoint(parseInt(d, x ? 16 : 10))).replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&quot;/g, '"').replace(/&apos;/g, "'").replace(/&amp;/g, "&");
  const shared = [...((await open("xl/sharedStrings.xml")) || "").matchAll(/<si\b[^>]*>([\s\S]*?)<\/si>/g)].map((m) => plain(m[1]));
  const sheet = await open([...files.keys()].filter((f) => /^xl\/worksheets\/sheet\d+\.xml$/.test(f)).sort((a, b) => parseInt(a.match(/\d+/g).at(-1)) - parseInt(b.match(/\d+/g).at(-1)))[0] || "");
  if (!sheet) throw new Error("no sheet");
  return [...sheet.matchAll(/<row\b[^>]*>([\s\S]*?)<\/row>/g)].map((row) => [...row[1].matchAll(/<c\b([^>]*?)(?:\/>|>([\s\S]*?)<\/c>)/g)].map(([, attrs, body = ""]) => {
    const value = /<v>([\s\S]*?)<\/v>/.exec(body), type = /\bt="(\w+)"/.exec(attrs)?.[1];
    return (type === "s" ? shared[Number(value?.[1])] : type === "inlineStr" ? plain(body) : value ? plain(value[1]) : "") || "";
  }).join(", ").replace(/\s*[\r\n]+\s*/g, " ")).filter((l) => l.replace(/[, ]/g, "")).join("\n");
}
