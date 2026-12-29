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
];
for (const [text, product, status, date] of cases) test(text, () => { const r = one(text); assert.deepEqual([r.product, r.status, r.date], [product, status, date]); });
test("one line can hold several products", () => assert.deepEqual(run("SRV-DB, Windows Server 2016, 10.0.14393.9784, SQL Server 2017, PowerShell 7.5.2").results.map((r) => r.product).sort(), ["PowerShell 7.5", "SQL Server 2017", "Windows Server 2016"]));
test("server names and addresses are not versions", () => {
  const r = run("SRV2016-APP\nsql-prod-01\n192.168.10.0\n10.0.17.1\nfile2019\nWindows 11 Pro\n.NET Framework 4.8");
  assert.equal(r.results.length, 0, JSON.stringify(r.results));
  assert.equal(r.notRecognised.length, 7);
});
test("SQL Server 2019 is not Windows Server 2019", () => assert.equal(one("SQL Server 2019").product, "SQL Server 2019"));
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
  for (const p of [...data.windowsServer, ...data.sqlServer, ...data.powershell, ...data.dotnet]) {
    const row = page.match(new RegExp(`<tr data-support-end="([^"]*)"><td><a[^>]*>${p.name.replace(/ LTS$/, "").replace(/[.]/g, "\\.")}(?: \\(\\w+\\))?</a>`));
    if (row) assert.equal(row[1], p.end || "", p.name);
  }
});
