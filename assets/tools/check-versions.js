// Finds product versions in free text and says what is out of support or about to be.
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

export function checkVersions(text, data, { language = "es", today = new Date().toISOString().slice(0, 10) } = {}) {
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
    const add = (product, state, notes, date, guide, source, version) => found.push({ line, product, version: version || null, status: state, date: date || null, notes, guide: guide[language] || guide.es, source });

    // Windows Server: a build number says more than the name, so it wins.
    const build = line.match(/(?:^|[^\d.])(?:10\.0\.|6\.[1-3]\.)?(26100|20348|17763|14393|9600|9200|7601)(?:\.(\d{1,5}))?(?![\d.])/);
    const named = line.match(/\b(?:win(?:dows)?[\s-]*(?:server|srv)?|server|ws)[\s-]*(2008|2012|2016|2019|2022|2025)(\s*r2)?\b/i);
    const isSql = named && /sql\s*$/i.test(line.slice(0, named.index));
    const os = build ? data.windowsServer.find((p) => p.build === Number(build[1]))
      : named && !isSql ? data.windowsServer.find((p) => p.id === `ws${named[1]}${named[2] || named[1] === "2008" ? "r2" : ""}`) : null;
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
      add(os.name, s.state, s.notes, date, os.guide, os.source, build ? build[1] + (build[2] ? "." + build[2] : "") : null);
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
        add(p.name, s.state, s.notes, s.date, p.guide, p.source, version);
      } else if (ps[1] === "5.1") add("Windows PowerShell 5.1", "ok", [t.ps5], null, data.powershell[0].guide, data.powershell[0].source, version);
      else if (Number(ps[1].split(".")[0]) >= 6 && older(ps[1], "7.4")) add(`PowerShell ${ps[1]}`, "expired", [t.psOld(data.powershell.at(-1).branch)], null, data.powershell[0].guide, data.powershell[0].source, version);
    }

    const net = line.match(/(?:^|\s|,|;)(?:\.net|dotnet)(?:\s+(?:core|runtime|sdk))*[\s:v-]*(\d+)(?:\.\d+)*/i);
    const n = net && !/framework/i.test(line) && data.dotnet.find((x) => x.branch === net[1]);
    if (n) { const s = support(n); add(n.name, s.state, s.notes, s.date, n.guide, n.source, null); }

    const entra = line.match(/\b(?:entra|azure\s*ad|aad)\s*connect(?:\s+sync)?\D{0,12}(\d+\.\d+\.\d+(?:\.\d+)?)/i);
    if (entra) {
      const e = data.entraConnect, bad = older(entra[1], e.minVersion);
      add(e.name, bad ? status(e.deadline) : "ok", [bad ? t.entraBad(e.minVersion, e.deadline) : t.entraOk(e.minVersion, e.deadline)], e.deadline, e.guide, e.source, entra[1]);
    }
    if (found.length === before) unknown.push(line);
  }
  const rank = { expired: 0, soon: 1, ok: 2 };
  found.sort((a, b) => rank[a.status] - rank[b.status] || String(a.date || "9999").localeCompare(String(b.date || "9999")));
  return {
    dataVersion: data.version, today, results: found, notRecognised: unknown, skippedLines: Math.max(0, lines.length - MAX_LINES),
    counts: { expired: found.filter((f) => f.status === "expired").length, soon: found.filter((f) => f.status === "soon").length, ok: found.filter((f) => f.status === "ok").length },
  };
}
