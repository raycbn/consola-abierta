// Pure functions behind the small free tools. They run in the browser and send nothing.
const SERVER = { 14393: "ws2016", 17763: "ws2019", 20348: "ws2022", 26100: "ws2025" };
const NAME = { ws2016: "Windows Server 2016", ws2019: "Windows Server 2019", ws2022: "Windows Server 2022", ws2025: "Windows Server 2025" };
const secure = (s) => s.releases.filter((r) => r[3]);
const behind = (s, rev) => ({ missing: s.releases.filter((r) => r[0] > rev).reduce((n, r) => n + r[3], 0), exploited: s.exploited.filter((x) => x[1] > rev).map((x) => x[0]) });

// Reads the text of systeminfo or Get-HotFix in any language: it only needs the build and the KB numbers.
export function readSystemInfo(text, exposure, patches) {
  const kbs = [...new Set([...text.matchAll(/\bKB(\d{6,7})\b/gi)].map((m) => "KB" + m[1]))];
  const build = Number(/\b10\.0\.(\d{5})\b/.exec(text)?.[1] || /\bbuild\s+(\d{5})\b/i.exec(text)?.[1] || 0) || null;
  const lists = [...Object.entries(exposure.servers).map(([id, s]) => [NAME[id], s, true]), ...Object.entries(patches.client).map(([v, s]) => ["Windows 11 " + v, s, false])];
  const isServer = /windows\s+server/i.test(text), isClient = /windows\s+1[01]\b/i.test(text);
  let options = lists.filter(([, s, server]) => (!build || s.build === build) && (isServer ? server : isClient ? !server : true));
  // Without a build (Get-HotFix), the KBs themselves say which product it is.
  const match = (s) => s.releases.filter((r) => kbs.includes(r[2])).at(-1);
  if (options.length > 1) options = options.filter(([, s]) => match(s));
  if (!options.length) return { build, kbs, product: null };
  const [product, s] = options[0], found = match(s), last = secure(s).at(-1);
  const out = { build: s.build, kbs, product, latest: { kb: last[2], build: `${s.build}.${last[0]}`, date: last[1] } };
  return found ? { ...out, installed: { kb: found[2], build: `${s.build}.${found[0]}`, date: found[1] }, ...behind(s, found[0]) } : out;
}

// Two builds of the same Windows Server version: what one has and the other lacks.
export function compareBuilds(a, b, exposure, details = {}) {
  const read = (t) => /^(?:10\.0\.)?(\d{5})\.(\d{1,6})$/.exec(String(t).replace(/\s/g, "")), x = read(a), y = read(b);
  if (!x || !y) return { error: "format" };
  if (x[1] !== y[1]) return { error: "different" };
  const id = SERVER[x[1]], s = exposure.servers[id];
  if (!s) return { error: "unknown" };
  const full = (rev) => s.hotpatch.find((h) => h[0] === rev)?.[1] ?? rev, revs = [full(+x[2]), full(+y[2])], low = Math.min(...revs), high = Math.max(...revs);
  const between = s.releases.filter((r) => r[0] > low && r[0] <= high), last = secure(s).at(-1);
  return { product: NAME[id], behind: revs[0] === revs[1] ? null : revs[0] < revs[1] ? "a" : "b", fixes: between.reduce((n, r) => n + r[3], 0), exploited: s.exploited.filter((e) => e[1] > low && e[1] <= high).map((e) => e[0]), updates: between.filter((r) => r[3]).map((r) => ({ kb: r[2], build: `${s.build}.${r[0]}`, date: r[1], fixes: r[3] })), bothMissing: s.releases.filter((r) => r[0] > high).reduce((n, r) => n + r[3], 0), latest: { kb: last[2], build: `${s.build}.${last[0]}` } };
}

const pad = (n) => String(n).padStart(2, "0"), iso = (d) => `${d.getUTCFullYear()}-${pad(d.getUTCMonth() + 1)}-${pad(d.getUTCDate())}`;
export function patchTuesday(year, month) {
  const first = new Date(Date.UTC(year, month - 1, 1)).getUTCDay();
  return new Date(Date.UTC(year, month - 1, 1 + ((9 - first) % 7) + 7));
}
// waves: [{ name, days, time: "22:00", hours }]. Months whose number is in "skip" get no waves.
export function patchCalendar(waves, { from, months = 12, skip = [], noWeekend = false }) {
  const out = [];
  let [y, m] = from.split("-").map(Number);
  for (let i = 0; i < months; i++, m === 12 ? (y++, m = 1) : m++) {
    const tuesday = patchTuesday(y, m), frozen = skip.includes(m), rows = [];
    if (!frozen) for (const w of waves) {
      const d = new Date(tuesday);
      d.setUTCDate(d.getUTCDate() + w.days);
      if (noWeekend) while ([0, 6].includes(d.getUTCDay())) d.setUTCDate(d.getUTCDate() + 1);
      rows.push({ ...w, date: iso(d) });
    }
    out.push({ month: `${y}-${pad(m)}`, tuesday: iso(tuesday), frozen, waves: rows });
  }
  return out;
}
const esc = (t) => String(t).replace(/[\\;,]/g, "\\$&").replace(/\r?\n/g, " ");
// Lines of an .ics file may not pass 75 bytes.
const fold = (line) => { const out = []; let now = "", size = 0; for (const c of line) { const n = new TextEncoder().encode(c).length; if (size + n > 73) { out.push(now); now = " "; size = 1; } now += c; size += n; } return [...out, now].join("\r\n"); };
export function toIcs(calendar, note = "", stamp = "20260101T000000Z") {
  const lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Consola Abierta//Patching calendar//EN", "CALSCALE:GREGORIAN"];
  for (const m of calendar) for (const [i, w] of m.waves.entries()) {
    const [h, min] = w.time.split(":").map(Number), end = new Date(Date.parse(w.date + "T00:00:00Z") + ((h + w.hours) * 60 + min) * 60e3), day = w.date.replace(/-/g, "");
    // Local time without a zone: the window is at that hour wherever the calendar is opened.
    lines.push("BEGIN:VEVENT", `UID:${day}-${i}@consolaabierta.com`, `DTSTAMP:${stamp}`, `DTSTART:${day}T${pad(h)}${pad(min)}00`, `DTEND:${iso(end).replace(/-/g, "")}T${pad(end.getUTCHours())}${pad(end.getUTCMinutes())}00`, "SUMMARY:" + esc(w.name), ...(note ? ["DESCRIPTION:" + esc(note)] : []), "END:VEVENT");
  }
  return [...lines, "END:VCALENDAR", ""].map(fold).join("\r\n");
}

// Availability: minutes allowed by a target, and what planned restarts and a chain of dependencies leave.
export function downtime({ target, restarts = 0, minutes = 0, chain = [], cost = 0 }) {
  if (!(target > 0 && target <= 100)) return null;
  const year = 365 * 24 * 60, allowed = (1 - target / 100) * year, planned = restarts * minutes * 12;
  const together = chain.reduce((p, x) => p * (x / 100), 1) * 100;
  return { day: allowed / 365, week: (allowed / 365) * 7, month: allowed / 12, year: allowed, planned, left: allowed - planned, chain: chain.length ? { percent: together, minutes: (1 - together / 100) * year, meets: together >= target } : null, cost: (cost / 60) * allowed };
}

export const normalCode = (text) => {
  const t = String(text).trim().toLowerCase();
  if (/^-\d{9,10}$/.test(t)) return "0x" + (Number(t) >>> 0).toString(16).padStart(8, "0");
  const hex = /(?:0x)?([0-9a-f]{8})\b/.exec(t);
  return hex ? "0x" + hex[1] : null;
};
