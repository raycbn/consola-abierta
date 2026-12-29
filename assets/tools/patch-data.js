// What to install now, and what a KB or a CVE means. Pure functions on exposure.json, patches.json and fixes.json.
const NAMES = { ws2025: "Windows Server 2025", ws2022: "Windows Server 2022", ws2019: "Windows Server 2019", ws2016: "Windows Server 2016" };
const kbLink = (kb) => (kb ? `https://support.microsoft.com/help/${kb.replace(/^KB/i, "")}` : null);
const cveLink = (cve) => `https://msrc.microsoft.com/update-guide/vulnerability/${cve}`;

// The latest security update of each product. "group": windows-server, windows-11, sql-server, exchange or all.
export function latestPatches(group, exposure, patches) {
  const out = [], wants = (g) => group === "all" || group === g;
  const system = (product, s, names) => {
    const secure = s.releases.filter((r) => r[3]), last = secure.at(-1), month = last[1].slice(0, 7), mine = secure.filter((r) => r[1].startsWith(month)), revs = new Set(mine.map((r) => r[0])), newest = s.releases.at(-1);
    out.push({ product, install: last[2], build: `${s.build}.${last[0]}`, date: last[1], vulnerabilitiesFixedThatMonth: mine.reduce((n, r) => n + r[3], 0), exploitedFixedThatMonth: s.exploited.filter((x) => revs.has(x[1])).map(([cve]) => ({ cve, name: names[cve][0], listed: names[cve][1], ransomware: names[cve][2], link: cveLink(cve) })), ...(newest[0] !== last[0] && { newerWithoutSecurityFixes: `${newest[2]} (${s.build}.${newest[0]})` }), link: kbLink(last[2]) });
  };
  if (wants("windows-server")) for (const id of Object.keys(NAMES)) system(NAMES[id], exposure.servers[id], exposure.cves);
  if (wants("windows-11")) for (const [v, s] of Object.entries(patches.client)) system(`Windows 11 ${v}`, s, patches.cves);
  if (wants("sql-server")) for (const v of Object.keys(patches.sql).sort().reverse()) for (const branch of ["CU", "GDR"]) {
    const r = patches.sql[v][branch]?.[0];
    if (r) out.push({ product: `SQL Server ${v}`, branch: branch === "CU" ? "CU: instances with any cumulative update" : "GDR: instances that never had a cumulative update", install: r[2], build: r[0], bulletin: r[1], vulnerabilitiesFixed: r[3], exploited: r[5], link: kbLink(r[2]) });
  }
  if (wants("exchange")) {
    const seen = new Set();
    for (const [name, date, build, kb, fixes, hits] of patches.exchange) { const line = name.split(" ").slice(0, 4).join(" "); if (!fixes || seen.has(line)) continue; seen.add(line); out.push({ product: name, install: kb, build, date, vulnerabilitiesFixed: fixes, exploited: hits, link: kbLink(kb) }); }
  }
  return out;
}

// A KB: what it updates and whether it was superseded. A CVE: where it is fixed and whether it is exploited.
export function lookupFix(id, exposure, patches, fixes) {
  const text = String(id).replace(/\s/g, ""), kb = /^(?:kb)?(\d{7})$/i.exec(text), cve = /^cve-?(\d{4})-?(\d{4,7})$/i.exec(text);
  if (kb) {
    const want = "KB" + kb[1], updates = [];
    const add = (product, build, date, fixed, newer) => updates.push({ product, build, date, vulnerabilitiesFixed: fixed, ...(newer ? { supersededBy: newer } : { latestSecurityUpdate: true }) });
    const system = (product, s) => { for (const r of s.releases) if (r[2] === want) { const last = s.releases.filter((x) => x[3]).at(-1); add(product, `${s.build}.${r[0]}`, r[1], r[3], last[0] > r[0] && `${last[2]} (${s.build}.${last[0]})`); } };
    for (const [i, s] of Object.entries(exposure.servers)) system(NAMES[i], s);
    for (const [v, s] of Object.entries(patches.client)) system(`Windows 11 ${v}`, s);
    for (const [v, t] of Object.entries(patches.sql)) for (const [branch, list] of Object.entries(t)) list.forEach((r, i) => { if (r[2] === want) add(`SQL Server ${v} (${branch})`, r[0], r[1], r[3], i > 0 && `${list[0][2]} (${list[0][0]})`); });
    for (const r of patches.exchange) if (r[3] === want) { const line = r[0].split(" ").slice(0, 4).join(" "), last = patches.exchange.find((x) => x[3] && x[0].startsWith(line)); add(r[0], r[2], r[1], r[4], last[3] !== want && `${last[3]} (${last[2]})`); }
    return { id: want, kind: "kb", found: updates.length > 0, updates, link: kbLink(want) };
  }
  if (cve) {
    const want = `CVE-${cve[1]}-${cve[2]}`, known = exposure.cves[want] || patches.cves[want], builds = fixes.cves[want], fixedIn = [];
    if (builds) fixes.servers.forEach((s, i) => builds[i] && fixedIn.push({ product: NAMES[s], build: `${exposure.servers[s].build}.${builds[i]}` }));
    for (const [v, s] of Object.entries(patches.client)) for (const [c, rev] of s.exploited) if (c === want) fixedIn.push({ product: `Windows 11 ${v}`, build: `${s.build}.${rev}` });
    for (const [v, t] of Object.entries(patches.sql)) for (const [branch, list] of Object.entries(t)) for (const r of list) if (r[5].includes(want)) fixedIn.push({ product: `SQL Server ${v} (${branch})`, build: r[0] });
    for (const r of patches.exchange) if (r[5].includes(want)) fixedIn.push({ product: r[0], build: r[2] });
    return { id: want, kind: "cve", found: Boolean(builds || known), ...(known && { name: known[0] }), exploited: known ? { listedByCisa: known[1], ransomware: known[2] } : null, fixedIn, link: cveLink(want) };
  }
  return { id: String(id).slice(0, 40), kind: "unknown", found: false };
}
