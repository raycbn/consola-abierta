// Finds product versions in free text and says what is out of support or about to be.
// "item" is the product and version alone, without anything else that the line had (server names, for example).
// Pure function: the page and the AI connector use this same file.
export const MAX_LINES = 500;
const T = {
  es: {
    ended: (d) => `Sin soporte desde el ${d}`, ends: (d) => `Con soporte hasta el ${d}`, noEnd: "Con soporte. Microsoft no ha publicado la fecha final",
    esuPast: (d) => `Los parches de pago (ESU) también terminaron el ${d}`, esu: (d) => `Con parches de pago (ESU), hasta el ${d}`,
    wuBad: (v, kb, d) => `Le falta un parche: necesita la ${v} (${kb}) o posterior antes del ${d}, o perderá Windows Update. No afecta si se actualiza por WSUS`,
    wuOk: "Tiene los certificados nuevos de Windows Update", wuAsk: (v) => `Falta el número de compilación completo para saber si perderá Windows Update. Necesita la ${v} o posterior`,
    client: "Este número también lo usa Windows de escritorio. Confirma que es un servidor", patch: (v) => `Hay una versión más reciente: ${v}`,
    entraBad: (v, d) => `Dejará de sincronizar el ${d}. Necesita la ${v} o posterior`, entraOk: (v, d) => `Cumple la versión mínima (${v}). Comprueba también que no use la cuenta antigua: es la otra condición del ${d}`,
    psOld: (v) => `Sin soporte. Es anterior a la ${v}, que también terminó`,
    editions: (p, e) => `Home y Pro: hasta el ${p}. Enterprise y Education: hasta el ${e}`, w10Old: "Sin soporte. Es anterior a la 22H2, la última, que también terminó",
    w10Any: "Vale para las versiones normales. Las LTSC tienen otras fechas", iot: (d) => `La edición IoT Enterprise tiene soporte hasta el ${d}`,
    behind: (x) => `Le ${x.missingUpdates === 1 ? "falta 1 actualización" : `faltan ${x.missingUpdates} actualizaciones`} de seguridad${x.since ? ` (la suya es del ${x.since})` : ""}: ${x.atLeast ? "al menos " : ""}${x.vulnerabilities} ${x.vulnerabilities === 1 ? "vulnerabilidad corregida" : "vulnerabilidades corregidas"} después${x.exploited ? `, ${x.exploited} con explotación confirmada${x.ransomware ? ` y ${x.ransomware} usadas en ransomware` : ""}` : ""}. Al día con la ${x.latest} (${x.latestKb})`,
    current: (d) => `Tiene todas las correcciones de seguridad de Windows publicadas hasta el ${d}`,
    netOld: "Sin soporte. Es anterior a .NET 8, que también terminó",
    ps5: "Es parte de Windows: su soporte es el del sistema operativo",
  },
  en: {
    ended: (d) => `Out of support since ${d}`, ends: (d) => `Supported until ${d}`, noEnd: "Supported. Microsoft has not published the end date",
    esuPast: (d) => `Paid patches (ESU) also ended on ${d}`, esu: (d) => `With paid patches (ESU), until ${d}`,
    wuBad: (v, kb, d) => `A patch is missing: it needs ${v} (${kb}) or later before ${d}, or it will lose Windows Update. Not affected if it updates through WSUS`,
    wuOk: "It has the new Windows Update certificates", wuAsk: (v) => `The full build number is needed to know whether it will lose Windows Update. It needs ${v} or later`,
    client: "Desktop Windows uses this number too. Confirm that it is a server", patch: (v) => `There is a newer version: ${v}`,
    entraBad: (v, d) => `It will stop syncing on ${d}. It needs ${v} or later`, entraOk: (v, d) => `It meets the minimum version (${v}). Also check that it does not use the old account: that is the other condition for ${d}`,
    psOld: (v) => `Out of support. It is older than ${v}, which has also ended`,
    editions: (p, e) => `Home and Pro: until ${p}. Enterprise and Education: until ${e}`, w10Old: "Out of support. It is older than 22H2, the last one, which has also ended",
    w10Any: "This is for the regular versions. LTSC editions have other dates", iot: (d) => `The IoT Enterprise edition is supported until ${d}`,
    behind: (x) => `It lacks ${x.missingUpdates} security ${x.missingUpdates === 1 ? "update" : "updates"}${x.since ? ` (its own is from ${x.since})` : ""}: ${x.atLeast ? "at least " : ""}${x.vulnerabilities} ${x.vulnerabilities === 1 ? "vulnerability" : "vulnerabilities"} fixed since then${x.exploited ? `, ${x.exploited} with confirmed exploitation${x.ransomware ? ` and ${x.ransomware} used in ransomware` : ""}` : ""}. Up to date with ${x.latest} (${x.latestKb})`,
    current: (d) => `It has every Windows security fix published up to ${d}`,
    netOld: "Out of support. It is older than .NET 8, which has also ended",
    ps5: "It is part of Windows: its support is that of the operating system",
  },
};
const YEAR = 365 * 864e5;
const older = (a, b) => {
  const x = a.split(".").map(Number), y = b.split(".").map(Number);
  for (let i = 0; i < Math.max(x.length, y.length); i++) if ((x[i] || 0) !== (y[i] || 0)) return (x[i] || 0) < (y[i] || 0);
  return false;
};
const worst = (a, b) => (["expired", "soon", "ok"].indexOf(a) < ["expired", "soon", "ok"].indexOf(b) ? a : b);

// "Server 2019" alone is Windows; after another product's name (SQL, Exchange, SharePoint...) it is not.
function namedServer(line) {
  for (const m of line.matchAll(/\b(?:(?:win(?:dows)?[\s-]*(?:server|srv)?|ws)|(server))[\s-]*(2008|2012|2016|2019|2022|2025)(\s*r2)?\b/gi)) {
    const word = (line.slice(Math.max(0, m.index - 40), m.index).match(/([a-z-]+)[\s-]*$/i) || [])[1];
    if (!m[1] || !word || /(?:hyper-?v|microsoft|storage|windows|essentials)$/i.test(word)) return m;
  }
  return null;
}
function desktop(line, list) {
  const name = line.match(/\b(?:windows|win)[\s-]*(10|11)\b(?!\.\d)/i);
  const number = line.match(name ? /(?:^|[^\d.])(?:10\.0\.)?(28000|26300|26200|26100|22631|22621|22000|19045|19044|17763|14393)(?:\.\d{1,5})?(?![\d.])/ : /(?:^|[^\d.])10\.0\.(28000|26300|26200|22631|22621|22000|19045)(?:\.\d{1,5})?(?![\d.])/);
  if (!name && !number) return null;
  const build = number && Number(number[1]), os = name ? Number(name[1]) : list.find((p) => p.build === build).os;
  const mine = list.filter((p) => p.os === os), isLtsc = /\blts[cb]\b/i.test(line), year = (line.match(/\blts[cb]\D{0,3}(20\d\d)\b/i) || line.match(/\b(20\d\d)\s*lts[cb]\b/i) || [])[1];
  const release = (line.match(/\b(\d\d(?:h[12]|0[1-9]))\b/i) || [])[1];
  if (isLtsc) return { p: mine.find((p) => p.ltsc && (year ? p.ltsc === year : p.build === build)) };
  const p = mine.find((p) => !p.ltsc && (build ? p.build === build : release && p.release === release.toUpperCase()));
  if (p || os === 11) return { p, build: number && number[0].replace(/^[^\d]/, "") };
  return release || build ? { old: release || build } : { p: mine.find((p) => p.release === "22H2"), any: true };
}

// What a Windows Server build still lacks. Updates are cumulative, so a lower build number lacks every later fix.
export function exposureOf(id, revision, data) {
  const s = data && data.servers[id];
  if (!s) return null;
  // A hotpatch has a lower number than the full update of its month, with the same security fixes.
  const own = new Map(s.hotpatch).get(revision) || revision, missing = s.releases.filter((r) => r[0] > own && r[3]), last = s.releases.filter((r) => r[3]).at(-1);
  const list = s.exploited.filter((x) => x[1] > own).map(([cve, fixedIn]) => ({ cve, name: data.cves[cve][0], listed: data.cves[cve][1], ransomware: data.cves[cve][2], fixedIn: `${s.build}.${fixedIn}`, link: `https://msrc.microsoft.com/update-guide/vulnerability/${cve}` })).sort((a, b) => b.listed.localeCompare(a.listed));
  return { missingUpdates: missing.length, vulnerabilities: missing.reduce((n, r) => n + r[3], 0), exploited: list.length, ransomware: list.filter((x) => x.ransomware).length, exploitedList: list, atLeast: own < s.releases[0][0],
    since: (s.releases.filter((r) => r[0] <= own).at(-1) || [])[1] || null, latest: `${s.build}.${last[0]}`, latestKb: last[2], latestDate: last[1], dataVersion: data.version };
}

export function checkVersions(text, data, { exposure = null, language = "es", today = new Date().toISOString().slice(0, 10) } = {}) {
  const t = T[language] || T.es, now = Date.parse(today);
  const status = (date) => (!date ? "ok" : Date.parse(date) < now ? "expired" : Date.parse(date) - now <= YEAR ? "soon" : "ok");
  const support = (p) => {
    const state = status(p.end), notes = [!p.end ? t.noEnd : state === "expired" ? t.ended(p.end) : t.ends(p.end)];
    if (p.esuEnd && state !== "ok") notes.push(status(p.esuEnd) === "expired" ? t.esuPast(p.esuEnd) : t.esu(p.esuEnd));
    return { state, notes, date: p.end };
  };
  const found = [], unknown = [];
  const lines = String(text || "").split(/\r?\n/).map((l) => l.trim().slice(0, 400)).filter(Boolean);
  for (const line of lines.slice(0, MAX_LINES)) {
    const before = found.length;
    const add = (product, state, notes, date, guide, source, version, item, risk) => found.push({ line, ...(risk && { exposure: risk }), product, item: item || [product.replace(/ LTS$/, ""), version].filter(Boolean).join(" "), version: version || null, status: state, date: date || null, notes, guide: guide[language] || guide.es, source });

    const pc = desktop(line, data.windowsClient);
    if (pc && pc.p) {
      const p = pc.p, iot = p.endIot && /\biot\b/i.test(line);
      const pro = p.endPro && /\b(?:home|pro|professional)\b/i.test(line), corp = !pro && /\b(?:enterprise|education)\b/i.test(line);
      const s = support({ ...p, end: iot ? p.endIot : p.endPro && !corp ? p.endPro : p.end, esuEnd: iot ? null : p.esuEnd });
      if (p.endPro && !pro && !corp) s.notes = [t.editions(p.endPro, p.end)];
      if (p.endIot && !iot) s.notes.push(t.iot(p.endIot));
      if (pc.any) s.notes.push(t.w10Any);
      add(p.name, s.state, s.notes, s.date, p.guide, pro ? p.sourcePro : p.source, pc.build, pc.any ? "Windows 10" : p.name + (iot ? " IoT" : p.endPro ? (pro ? " Pro" : corp ? " Enterprise" : "") : ""));
    } else if (pc && pc.old) {
      const p = data.windowsClient.find((x) => x.id === "w10-22h2");
      add("Windows 10", "expired", [t.w10Old], null, p.guide, p.source, String(pc.old));
    }

    // Windows Server: a build number says more than the name, so it wins.
    const build = !pc && line.match(/(?:^|[^\d.])(?:10\.0\.|6\.[1-3]\.)?(26100|20348|17763|14393|9600|9200|7601)(?:\.(\d{1,5}))?(?![\d.])/);
    const named = pc ? null : namedServer(line);
    const os = build ? data.windowsServer.find((p) => p.build === Number(build[1]))
      : named ? data.windowsServer.find((p) => p.id === `ws${named[2]}${named[3] || named[2] === "2008" ? "r2" : ""}`) : null;
    if (os) {
      const s = support(os), u = os.updates;
      let date = s.date;
      if (u) {
        const needed = `${os.build}.${u.minRevision}`;
        if (build && build[2]) {
          if (Number(build[2]) < u.minRevision) {
            s.notes.push(t.wuBad(needed, u.kb, u.deadline)); s.state = worst(s.state, status(u.deadline));
            if (Date.parse(u.deadline) < Date.parse(date)) date = u.deadline;
          } else s.notes.push(t.wuOk);
        } else s.notes.push(t.wuAsk(needed));
      }
      if (build && !/server|srv|ws\s*20/i.test(line) && [26100, 17763, 14393, 9600, 9200, 7601].includes(os.build)) s.notes.push(t.client);
      const risk = build && build[2] ? exposureOf(os.id, Number(build[2]), exposure) : null;
      if (risk) {
        s.notes.push(risk.missingUpdates ? t.behind(risk) : t.current(risk.latestDate));
        if (risk.exploited && s.state !== "expired") s.state = "patch";
      }
      add(os.name, s.state, s.notes, date, os.guide, os.source, build ? build[1] + (build[2] ? "." + build[2] : "") : null, null, risk);
    }

    const sqlName = line.match(/\bsql(?:[\s-]*server)?[\s-]*(2012|2014|2016|2017|2019|2022|2025)\b/i), sqlBuild = line.match(/(?:^|[^\d.])(1[1-7])\.0\.\d{4}(?:\.\d+)?(?![\d.])/);
    const sql = data.sqlServer.find((p) => (sqlName ? p.id === "sql" + sqlName[1] : sqlBuild && p.major === Number(sqlBuild[1])));
    if (sql) { const s = support(sql); add(sql.name, s.state, s.notes, s.date, sql.guide, sql.source, sqlBuild ? sqlBuild[0].replace(/^[^\d]/, "") : null); }

    const ps = line.match(/\b(?:powershell|pwsh)(?:\s+core)?[\s:v-]*(\d+\.\d+)(\.\d+)?/i);
    if (ps) {
      const p = data.powershell.find((x) => x.branch === ps[1]), version = ps[1] + (ps[2] || "");
      if (p) {
        const s = support(p);
        if (p.latest && ps[2] && older(version, p.latest)) s.notes.push(t.patch(p.latest));
        add(p.name, s.state, s.notes, s.date, p.guide, p.source, version, `PowerShell ${version}`);
      } else if (ps[1] === "5.1") add("Windows PowerShell 5.1", "ok", [t.ps5], null, data.powershell[0].guide, data.powershell[0].source, version, `PowerShell ${version}`);
      else if (Number(ps[1].split(".")[0]) >= 6 && older(ps[1], "7.4")) add(`PowerShell ${ps[1]}`, "expired", [t.psOld(data.powershell.at(-1).branch)], null, data.powershell[0].guide, data.powershell[0].source, version, `PowerShell ${version}`);
    }

    const net = line.match(/(?:^|\s|,|;)(?:\.net|dotnet)(?:\s+(?:core|runtime|sdk))*[\s:v-]*(\d+)(?:\.\d+)*/i);
    const n = net && !/framework/i.test(line) && data.dotnet.find((x) => x.branch === net[1]);
    if (n) { const s = support(n); add(n.name, s.state, s.notes, s.date, n.guide, n.source, null); }
    else if (net && !/framework/i.test(line) && (/^[567]$/.test(net[1]) || (Number(net[1]) < 5 && /core/i.test(net[0])))) add(`.NET${/core/i.test(net[0]) ? " Core" : ""} ${net[1]}`, "expired", [t.netOld], null, data.dotnet[0].guide, data.dotnet[0].source, null);

    const entra = line.match(/\b(?:entra|azure\s*ad|aad)\s*connect(?:\s+sync)?\D{0,12}(\d+\.\d+\.\d+(?:\.\d+)?)/i);
    if (entra) {
      const e = data.entraConnect, bad = older(entra[1], e.minVersion);
      add(e.name, bad ? status(e.deadline) : "ok", [bad ? t.entraBad(e.minVersion, e.deadline) : t.entraOk(e.minVersion, e.deadline)], e.deadline, e.guide, e.source, entra[1]);
    }
    for (const p of data.products) if (new RegExp(`(?:^|[^a-z0-9])${p.match}`, "i").test(line)) { const s = support(p); add(p.name, s.state, s.notes, s.date, p.guide, p.source, null); }

    if (found.length === before) unknown.push(line);
  }
  const rank = { expired: 0, patch: 1, soon: 2, ok: 3 };
  found.sort((a, b) => rank[a.status] - rank[b.status] || String(a.date || "9999").localeCompare(String(b.date || "9999")));
  return {
    dataVersion: data.version, today, results: found, notRecognised: unknown, skippedLines: Math.max(0, lines.length - MAX_LINES),
    counts: { expired: found.filter((f) => f.status === "expired").length, patch: found.filter((f) => f.status === "patch").length, soon: found.filter((f) => f.status === "soon").length, ok: found.filter((f) => f.status === "ok").length },
  };
}
