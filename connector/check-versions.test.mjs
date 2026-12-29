import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { checkVersions } from "../assets/tools/check-versions.js";

const data = JSON.parse(readFileSync(new URL("../assets/data/support-dates.json", import.meta.url)));
const run = (text, today = "2026-12-29", language = "en") => checkVersions(text, data, { today, language });
const one = (text, today) => { const r = run(text, today); assert.equal(r.results.length, 1, text + " -> " + JSON.stringify(r.results.map((x) => x.product))); return r.results[0]; };
const cases = [
  ["SRV01, Windows Server 2016", "Windows Server 2016", "soon", "2027-01-12"],
  ["SRV01;Microsoft Windows Server 2019 Standard;10.0.17763.8000", "Windows Server 2019", "soon", "2027-05-17"],
  ["Windows Server 2019 10.0.17763.9625", "Windows Server 2019", "ok", "2029-01-09"],
  ["Windows Server 2022 20348.5386", "Windows Server 2022", "ok", "2031-10-14"],
  ["Windows Server 2025 (OS Build 26100.6583)", "Windows Server 2025", "soon", "2027-06-19"],
  ["Windows Server 2012 R2 Datacenter", "Windows Server 2012 R2", "expired", "2023-10-10"],
  ["Windows Server 2012", "Windows Server 2012", "expired", "2023-10-10"],
  ["win2008r2", "Windows Server 2008 R2", "expired", "2020-01-14"],
  ["SQL Server 2017 Standard", "SQL Server 2017", "soon", "2027-10-12"],
  ["Microsoft SQL Server 13.0.6300.2", "SQL Server 2016", "expired", "2026-07-14"],
  ["SQL2022", "SQL Server 2022", "ok", "2033-01-11"],
  ["PowerShell 7.4.12", "PowerShell 7.4", "expired", "2026-11-10"],
  ["pwsh 7.6.1", "PowerShell 7.6 LTS", "ok", "2028-11-14"],
  [".NET 8.0.11", ".NET 8", "expired", "2026-11-10"],
  ["Azure AD Connect 2.4.18.0", "Entra Connect Sync", "soon", "2027-04-07"],
  ["Entra Connect Sync version 2.6.92.0", "Entra Connect Sync", "ok", "2027-04-07"],
  ["PC01, Windows 11 24H2 Enterprise", "Windows 11 24H2", "soon", "2027-10-12"],
  ["Microsoft Windows 11 Pro 24H2 10.0.26100.7000", "Windows 11 24H2", "expired", "2026-10-13"],
  ["Windows 11 25H2", "Windows 11 25H2", "soon", "2027-10-12"],
  ["10.0.22631.4602", "Windows 11 23H2", "expired", "2025-11-11"],
  ["Windows 11 Enterprise LTSC 2024", "Windows 11 Enterprise LTSC 2024", "ok", "2029-10-09"],
  ["Windows 10 Enterprise 22H2 19045.6456", "Windows 10 22H2", "expired", "2025-10-14"],
  ["Windows 10", "Windows 10 22H2", "expired", "2025-10-14"],
  ["Windows 10 21H2", "Windows 10", "expired", null],
  ["Windows 10 1809", "Windows 10", "expired", null],
  ["Windows 10 Enterprise LTSC 2021", "Windows 10 Enterprise LTSC 2021", "soon", "2027-01-12"],
  ["Windows 10 IoT Enterprise LTSC 2021", "Windows 10 Enterprise LTSC 2021", "ok", "2032-01-13"],
  ["Windows 10 Enterprise LTSC 10.0.17763.9625", "Windows 10 Enterprise LTSC 2019", "ok", "2029-01-09"],
  ["SRV-MAIL, Exchange Server 2019 CU15", "Exchange Server 2019", "expired", "2025-10-14"],
  ["Microsoft Exchange Server Subscription Edition RTM", "Exchange Server SE", "ok", null],
  ["SharePoint Server 2019", "SharePoint Server 2019", "expired", "2026-07-14"],
  ["SCVMM 2016", "System Center 2016", "soon", "2027-01-11"],
  ["System Center 2022 Operations Manager", "System Center 2022", "ok", "2032-04-13"],
  ["System Center Operations Manager 2019", "System Center 2019", "ok", "2029-04-09"],
  ["Microsoft Office LTSC Professional Plus 2021", "Office LTSC 2021", "expired", "2026-10-13"],
  ["Office 2021", "Office 2021", "expired", "2026-10-13"],
  [".NET 11.0.1", ".NET 11", "ok", null],
  ["1 x .NET 6.0.48", ".NET 6", "expired", null],
  [".NET Core 3.1", ".NET Core 3", "expired", null],
  [".NET Framework 4.6.2", ".NET Framework 4.6.2", "soon", "2027-01-12"],
  ["Visual Studio Professional 2017", "Visual Studio 2017", "soon", "2027-04-13"],
  ["Team Foundation Server 2017", "Team Foundation Server 2017", "soon", "2027-01-11"],
  ["Hyper-V Server 2016", "Windows Server 2016", "soon", "2027-01-12"],
  ["Microsoft Windows Storage Server 2016", "Windows Server 2016", "soon", "2027-01-12"],
];
for (const [text, product, status, date] of cases) test(text, () => { const r = one(text); assert.deepEqual([r.product, r.status, r.date], [product, status, date]); });
test("the item alone gives the same answer and carries nothing else from the line", () => {
  for (const [text] of cases) for (const r of run("PC-SECRET01; " + text).results) { assert.doesNotMatch(r.item, /SECRET/); const again = one(r.item); assert.deepEqual([again.product, again.status, again.date, again.item, again.notes], [r.product, r.status, r.date, r.item, r.notes], `${text} -> ${r.item}`); }
});
test("one line can hold several products", () => assert.deepEqual(run("SRV-DB, Windows Server 2016, 10.0.14393.9784, SQL Server 2017, PowerShell 7.5.2").results.map((r) => r.product).sort(), ["PowerShell 7.5", "SQL Server 2017", "Windows Server 2016"]));
test("server names and addresses are not versions", () => {
  const r = run("SRV2016-APP\nsql-prod-01\n192.168.10.0\n10.0.17.1\nfile2019\nWindows 11 Pro\n.NET Framework 4.8");
  assert.equal(r.results.length, 0, JSON.stringify(r.results));
  assert.equal(r.notRecognised.length, 7);
});
test("SQL Server 2019 is not Windows Server 2019", () => assert.equal(one("SQL Server 2019").product, "SQL Server 2019"));
test("an unknown edition shows both Windows 11 dates", () => assert.match(one("Windows 11 25H2").notes.join(), /2027-10-12.*2028-10-10/));
test("another product's year is not Windows Server", () => assert.deepEqual(run("Exchange Server 2019 on Windows Server 2022").results.map((r) => r.product).sort(), ["Exchange Server 2019", "Windows Server 2022"]));
test("what the inventory script prints is understood", () => {
  const r = run("3 x Microsoft Windows Server 2019 Standard 10.0.17763.9625\n1 x SQL Server 14.0.3465.1 Standard Edition\n2 x PowerShell 7.6.1\n1 x .NET 8.0.11\n1 x Microsoft Windows 11 Enterprise 24H2 10.0.26100.7000");
  assert.deepEqual([r.results.length, r.notRecognised.length], [5, 0], JSON.stringify(r));
});
test("a build without a revision asks for it", () => assert.ok(one("Windows Server 2022").notes.some((n) => /full build/.test(n))));
test("a bare build warns that it may be desktop Windows", () => assert.ok(one("10.0.26100.34034").notes.some((n) => /Desktop/.test(n))));
test("a date that has passed is expired", () => assert.equal(one("Windows Server 2016 10.0.14393.9784", "2027-01-13").status, "expired"));
test("the last day is still supported", () => assert.equal(one("Windows Server 2016 10.0.14393.9784", "2027-01-12").status, "soon"));
test("paid patches are mentioned", () => assert.ok(one("Windows Server 2016").notes.some((n) => n.includes("2030-01-08"))));
test("long and hostile input ends quickly", () => { const s = Date.now(); run(("a".repeat(5000) + "\n").repeat(2000)); run("sql server ".repeat(20000)); run("10.0.".repeat(50000)); assert.ok(Date.now() - s < 1500); });
test("skipped lines are counted", () => assert.equal(run("Windows Server 2022\n".repeat(600)).skippedLines, 100));
test("an old PowerShell gets no invented date", () => { const r = one("PowerShell 7.2.1"); assert.equal(r.status, "expired"); assert.equal(r.date, null); assert.doesNotMatch(r.notes.join(), /\d{4}-/); });
test("both languages have a guide for every result", () => { for (const l of ["es", "en"]) for (const r of run(cases.map((c) => c[0]).join("\n"), undefined, l).results) assert.match(r.guide, new RegExp(`^https://consolaabierta.com/${l}/`)); });
test("the dates match the public version tables", () => {
  const page = readFileSync(new URL("../es/versiones/index.html", import.meta.url), "utf8");
  let rows = 0;
  for (const p of [...data.windowsServer, ...data.sqlServer, ...data.powershell, ...data.dotnet, ...data.windowsClient, ...data.products]) {
    const row = page.match(new RegExp(`<tr data-support-end="([^"]*)"><td><a[^>]*>${p.name.replace(/ LTS$/, "").replace(/[.]/g, "\\.")}(?: \\(\\w+\\))?</a>`));
    if (row) rows += 1;
    if (row) assert.equal(row[1], p.endPro || p.end || "", p.name);
  }
  assert.ok(rows >= 30, `only ${rows} rows found`);
});

const exposure = JSON.parse(readFileSync(new URL("../assets/data/exposure.json", import.meta.url)));
const risk = (text, language = "en") => checkVersions(text, data, { today: "2026-12-29", language, exposure }).results[0];
test("a server from June 2021 lacks PrintNightmare, and July's emergency update has it", () => {
  assert.ok(risk("Windows Server 2019 17763.1999").exposure.exploitedList.some((x) => x.cve === "CVE-2021-34527" && x.fixedIn === "17763.2029"));
  assert.ok(!risk("Windows Server 2019 17763.2029").exposure.exploitedList.some((x) => x.cve === "CVE-2021-34527"));
});
test("an unpatched server is marked even while it has support", () => { const r = risk("Windows Server 2019 17763.8000"); assert.equal(r.status, "patch"); assert.match(r.notes.join(), /lacks \d+ security updates.*confirmed exploitation/); });
test("the newest build lacks nothing", () => { for (const [id, s] of Object.entries(exposure.servers)) { const last = s.releases.filter((r) => r[3]).at(-1), r = risk(`Windows Server 10.0.${s.build}.${last[0]}`); assert.equal(r.exposure.missingUpdates, 0, id); assert.notEqual(r.status, "patch"); } });
test("a hotpatched server counts as that month's update", () => { const s = exposure.servers.ws2025, [rev, full] = s.hotpatch.at(-1); assert.deepEqual(risk(`Windows Server 2025 26100.${rev}`).exposure.vulnerabilities, risk(`Windows Server 2025 26100.${full}`).exposure.vulnerabilities); });
test("newer builds never lack more", () => { for (const [id, s] of Object.entries(exposure.servers)) { let before = Infinity; for (const [rev] of s.releases) { const n = risk(`Windows Server 10.0.${s.build}.${rev}`).exposure.vulnerabilities; assert.ok(n <= before, id + rev); before = n; } } });
test("without a revision or without data there is no exposure", () => { assert.equal(risk("Windows Server 2019").exposure, undefined); assert.equal(one("Windows Server 2019 17763.8000").exposure, undefined); assert.equal(risk("Windows Server 2012 R2 6.3.9600.21000").exposure, undefined); });
