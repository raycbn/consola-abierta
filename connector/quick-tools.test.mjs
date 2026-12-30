import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { compareBuilds, downtime, normalCode, patchCalendar, patchTuesday, readSystemInfo, toIcs } from "../assets/tools/quick-tools.js";
const read = (f) => JSON.parse(readFileSync(new URL(`../assets/data/${f}.json`, import.meta.url))), exposure = read("exposure"), patches = read("patches");
const s22 = exposure.servers.ws2022, first = s22.releases.filter((r) => r[3]).at(-3), last = s22.releases.filter((r) => r[3]).at(-1);

test("systeminfo in Spanish and English", () => {
  for (const text of [`Nombre del sistema operativo: Microsoft Windows Server 2022 Standard\nVersión: 10.0.20348 N/D Compilación 20348\n[01]: ${first[2]}\n[02]: KB5012170`, `OS Name: Microsoft Windows Server 2022 Datacenter\r\nOS Version: 10.0.20348 N/A Build 20348\r\nHotfix(s): 2 Hotfix(s) Installed.\r\n [01]: ${first[2]}`]) {
    const r = readSystemInfo(text, exposure, patches);
    assert.equal(r.product, "Windows Server 2022"); assert.equal(r.installed.kb, first[2]); assert.ok(r.missing > 0);
    assert.equal(r.missing, s22.releases.filter((x) => x[0] > first[0]).reduce((n, x) => n + x[3], 0));
  }
});
test("26100 is told apart by the product name", () => {
  assert.equal(readSystemInfo("Microsoft Windows Server 2025 Standard 10.0.26100", exposure, patches).product, "Windows Server 2025");
  assert.equal(readSystemInfo("Microsoft Windows 11 Enterprise 10.0.26100", exposure, patches).product, "Windows 11 24H2");
});
test("only KBs, up to date, and nothing known", () => {
  const r = readSystemInfo(last[2], exposure, patches); assert.equal(r.product, "Windows Server 2022"); assert.equal(r.missing, 0);
  assert.equal(readSystemInfo("hello KB1234567", exposure, patches).product, null);
  assert.equal(readSystemInfo("Windows Server 2022 10.0.20348 KB1234567", exposure, patches).installed, undefined);
});
test("comparing two builds", () => {
  const r = compareBuilds(`20348.${first[0]}`, `10.0.20348.${last[0]}`, exposure);
  assert.equal(r.behind, "a"); assert.equal(r.bothMissing, 0); assert.ok(r.fixes > 0 && r.updates.length === 2);
  assert.equal(compareBuilds(`20348.${last[0]}`, `20348.${last[0]}`, exposure).behind, null);
  assert.equal(compareBuilds("20348.1", "17763.1", exposure).error, "different"); assert.equal(compareBuilds("x", "17763.1", exposure).error, "format");
  const [hot, full] = s22.hotpatch.at(-1); assert.equal(compareBuilds(`20348.${hot}`, `20348.${full}`, exposure).fixes, 0);
});
test("Patch Tuesday and waves", () => {
  for (const [y, m, d] of [[2027, 1, 12], [2027, 6, 8], [2026, 12, 8], [2027, 9, 14]]) assert.equal(patchTuesday(y, m).toISOString().slice(0, 10), `${y}-${String(m).padStart(2, "0")}-${String(d).padStart(2, "0")}`);
  const plan = patchCalendar([{ name: "a", days: 4, time: "23:00", hours: 3 }], { from: "2026-11", months: 3, skip: [12], noWeekend: true });
  assert.deepEqual(plan.map((m) => m.frozen), [false, true, false]); assert.equal(plan[2].month, "2027-01"); assert.equal(plan[2].waves[0].date, "2027-01-18");
});
test("the calendar file crosses midnight and folds long lines", () => {
  const ics = toIcs(patchCalendar([{ name: "Ventana, ñ; larga ".repeat(6), days: 2, time: "23:30", hours: 2 }], { from: "2027-01", months: 1 }), "nota");
  assert.match(ics, /DTSTART:20270114T233000\r\nDTEND:20270115T013000/); assert.ok(ics.split("\r\n").every((l) => new TextEncoder().encode(l).length <= 75)); assert.match(ics, /Ventana\\, ñ\\;/);
});
test("downtime", () => {
  const r = downtime({ target: 99.9, restarts: 1, minutes: 15, chain: [99.9, 99.9] });
  assert.equal(Math.round(r.year), 526); assert.equal(r.planned, 180); assert.equal(r.chain.meets, false); assert.equal(r.chain.percent.toFixed(2), "99.80"); assert.equal(downtime({ target: 0 }), null);
});
test("error codes in hexadecimal and decimal", () => { assert.equal(normalCode("0X80244022"), "0x80244022"); assert.equal(normalCode("-2145107934"), "0x80244022"); assert.equal(normalCode("error"), null); });
