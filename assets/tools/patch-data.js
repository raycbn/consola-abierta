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

const plain = (t) => t.replace(/<[^>]+>/g, "`").replace(/``/g, "`");
const TYPES = ["Remote Code Execution", "Elevation of Privilege", "Information Disclosure", "Denial of Service", "Security Feature Bypass", "Tampering", "Spoofing"];
const testsFor = (counts, tests, l, max = 8) => tests.map((t) => ({ test: plain(t[l]), flaws: Object.entries(counts).reduce((n, [name, c]) => n + (t.components.some((w) => name.includes(w)) ? c : 0), 0) })).filter((t) => t.flaws).sort((a, b) => b.flaws - a.flaws).slice(0, max);
const serverOf = (want, exposure) => { for (const [id, s] of Object.entries(exposure.servers)) { const r = s.releases.find((x) => x[2] === want); if (r) return [id, s, r]; } return null; };

// What a Windows Server update changes: types of flaw, the ones to worry about and what to test afterwards.
export function explainUpdate(id, exposure, patches, fixes, details, tests, language) {
  const base = lookupFix(id, exposure, patches, fixes), hit = base.kind === "kb" && serverOf(base.id, exposure);
  if (!hit) return { ...base, note: base.found ? "Breakdown by type and component exists only for Windows Server updates since July 2026." : "Not in our data: it may still exist. Send the user to the official page instead of guessing." };
  const [sid, s, r] = hit, col = fixes.servers.indexOf(sid), mine = Object.entries(fixes.cves).filter(([, v]) => v[col] === r[0]).map(([c]) => c);
  const known = mine.filter((c) => TYPES.includes(details.cves[c]?.[1])), count = (i) => known.reduce((o, c) => ({ ...o, [details.cves[c][i]]: (o[details.cves[c][i]] || 0) + 1 }), {}), areas = count(0);
  const remote = known.filter((c) => details.cves[c][4]).sort((a, b) => details.cves[b][3] - details.cves[a][3]);
  const month = r[1].slice(0, 7) >= "2026-07";
  return {
    ...base, restartRequired: true, cumulative: true, exploited: s.exploited.filter((x) => x[1] === r[0]).map(([c]) => ({ cve: c, name: exposure.cves[c][0], listed: exposure.cves[c][1], ransomware: exposure.cves[c][2], link: cveLink(c) })),
    ...(month && known.length && { byType: count(1), critical: known.filter((c) => details.cves[c][2] === "Critical").length, reachableWithoutAccount: { count: remote.length, highest: remote.slice(0, 8).map((c) => ({ cve: c, component: details.cves[c][0], type: details.cves[c][1], cvss: details.cves[c][3] })) }, testAfterwards: testsFor(areas, tests, language) }),
    verify: `[int]$v.CurrentBuild -eq ${s.build} -and $v.UBR -ge ${r[0]}  # $v = Get-ItemProperty 'HKLM:\\SOFTWARE\\Microsoft\\Windows NT\\CurrentVersion'`,
    remove: sid === "ws2016" ? `wusa /uninstall /kb:${base.id.slice(2)}` : `Get-WindowsPackage -Online | Where-Object PackageName -like '*RollupFix*${s.build}.${r[0]}*'  # then Remove-WindowsPackage -Online -PackageName <name>`,
    knownIssues: kbLink(base.id), doNotGuess: "Known issues are only on the official page. The tests are ordered by how many flaws each component had, not by reported problems.",
  };
}

// The facts of a change request for this month's update on the versions the user has. The assistant writes it; this gives what must not be invented.
export function changePlan(products, exposure, fixes, details, tests, language) {
  const es = language === "es", say = (a, b) => (es ? a : b);
  const items = products.map((id) => {
    const s = exposure.servers[id], last = s.releases.filter((r) => r[3]).at(-1), previous = s.releases.filter((r) => r[3]).at(-2), col = fixes.servers.indexOf(id), areas = {};
    for (const [c, v] of Object.entries(fixes.cves)) if (v[col] > previous[0] && details.cves[c]) areas[details.cves[c][0]] = (areas[details.cves[c][0]] || 0) + 1;
    return { product: NAMES[id], install: last[2], targetBuild: `${s.build}.${last[0]}`, published: last[1], fixesSincePrevious: last[3], exploitedFixed: s.exploited.filter((x) => x[1] === last[0]).map((x) => x[0]), previousBuild: `${s.build}.${previous[0]} (${previous[2]})`, knownIssues: kbLink(last[2]), testAfterwards: testsFor(areas, tests, language, 6),
      rollback: id === "ws2016" ? `wusa /uninstall /kb:${last[2].slice(2)}` : `Get-WindowsPackage -Online | Where-Object PackageName -like '*RollupFix*${s.build}.${last[0]}*' | ForEach-Object { Remove-WindowsPackage -Online -PackageName $_.PackageName -NoRestart }` };
  });
  return {
    items,
    before: [say("Copia o instantánea reciente, y comprobado que se puede restaurar. En un controlador de dominio, copia del estado del sistema: no uses una instantánea como marcha atrás.", "A recent backup or snapshot, checked that it can be restored. On a domain controller, a system state backup: do not use a snapshot as the way back."), say("Al menos 10 GB libres en la unidad del sistema.", "At least 10 GB free on the system drive."), say("Sin reinicios pendientes de antes.", "No restart pending from before."), say("Problemas conocidos leídos hoy en la página oficial de cada actualización.", "Known issues read today on the official page of each update."), say("Servicios que ahora están en marcha, guardados en un archivo para comparar.", "Services running now, saved to a file to compare.")],
    commands: { before: "Get-Service | Where-Object Status -eq Running | Select-Object -ExpandProperty Name | Set-Content C:\\Temp\\before.txt", build: "$v = Get-ItemProperty 'HKLM:\\SOFTWARE\\Microsoft\\Windows NT\\CurrentVersion'; \"$($v.CurrentBuild).$($v.UBR)\"", after: "Compare-Object (Get-Content C:\\Temp\\before.txt) (Get-Service | Where-Object Status -eq Running).Name", errors: "Get-WinEvent -FilterHashtable @{ LogName = 'System'; Level = 1, 2; StartTime = (Get-Date).AddHours(-1) } -ErrorAction SilentlyContinue | Select-Object -First 20 TimeCreated, ProviderName, Message" },
    stopIf: [say("El servidor de pruebas no arranca o una aplicación suya no funciona.", "The test server does not start or one of its applications does not work."), say("Un controlador de dominio no replica después de reiniciar (repadmin /replsummary).", "A domain controller does not replicate after the restart (repadmin /replsummary)."), say("Falla la misma comprobación en dos servidores de la misma tanda.", "The same check fails on two servers of the same wave.")],
    askTheUser: [say("Ventana, quién aprueba y quién avisa a los usuarios.", "Window, who approves and who tells the users."), say("Qué servidores son controladores de dominio, clústeres o están expuestos a internet.", "Which servers are domain controllers, clusters or exposed to the internet."), say("Qué aplicación hay que probar en cada uno y quién la prueba.", "Which application has to be tested on each and who tests it."), say("Cuánto tarda la restauración, medido, y a partir de qué hora ya no da tiempo.", "How long the restore takes, measured, and the time after which there is no room for it.")],
    honesty: say("Marca como pendiente lo que el usuario no haya contestado. No inventes responsables, tiempos ni resultados de pruebas.", "Mark as pending whatever the user has not answered. Do not invent owners, times or test results."),
  };
}
