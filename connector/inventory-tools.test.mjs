import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { test } from "node:test";
import { checkVersions } from "../assets/tools/check-versions.js";
import { calendarOf, compareInventories, patchOrder, readXlsx, serverOf, whatIf } from "../assets/tools/inventory-tools.js";
const read = (f) => JSON.parse(readFileSync(new URL(`../assets/data/${f}.json`, import.meta.url)));
const data = read("support-dates"), exposure = read("exposure"), today = "2026-12-29", options = { exposure, today };
const last = (id) => `${exposure.servers[id].build}.${exposure.servers[id].releases.filter((r) => r[3]).at(-1)[0]}`;

test("server names, and lines without one", () => {
  assert.equal(serverOf("SRV-A, Windows Server 2019, 17763.1"), "SRV-A");
  assert.equal(serverOf('"SRV-B";"Windows Server 2019"'), "SRV-B");
  assert.equal(serverOf("Windows Server 2019, 17763.1"), null);
  assert.equal(serverOf("3 x Windows Server 2019 10.0.17763.1"), null);
});
test("patching order and what-if", () => {
  const r = checkVersions(`A, Windows Server 2022, ${last("ws2022")}\nB, Windows Server 2022, 20348.4830\nC, Windows Server 2016, 14393.5000\nD, SQL Server 2019`, data, options).results;
  assert.deepEqual(patchOrder(r).map((x) => serverOf(x.line)), ["C", "B"]);
  const none = whatIf(r, 0), one = whatIf(r, 1), all = whatIf(r, 9);
  assert.equal(none.after.exploited, none.before.exploited);
  assert.ok(one.after.exploited < one.before.exploited && one.after.servers === 1);
  assert.deepEqual([all.after.exploited, all.after.servers, all.patched], [0, 0, 2]);
});
test("comparison between two inventories", () => {
  const c = compareInventories(`A, Windows Server 2022, 20348.4830\nB, Windows Server 2019, ${last("ws2019")}\nC, Windows Server 2016, 14393.9000\nD, SQL Server 2017\nE, Windows Server 2019`, `a, Windows Server 2022, ${last("ws2022")}\nB, Windows Server 2019, 17763.8000\nC, Windows Server 2016, 14393.9000\nD, SQL Server 2022\nF, Windows Server 2025`, data, options);
  assert.deepEqual(c.better.map((x) => x.server), ["a", "D"]); assert.deepEqual(c.worse.map((x) => x.server), ["B"]);
  assert.deepEqual([c.same, c.added[0].server, c.gone[0].server, c.unnamed], [1, "F", "E", 0]);
});
test("calendar: future dates only, one per product", () => {
  const ics = calendarOf(checkVersions("A, Windows Server 2016\nB, Windows Server 2016\nC, SQL Server 2014", data, options).results, { language: "en", today });
  assert.equal(ics.match(/BEGIN:VEVENT/g).length, 1); assert.match(ics, /DTSTART;VALUE=DATE:20270112/); assert.match(ics, /list: 2/);
  assert.equal(calendarOf(checkVersions("SQL Server 2014", data, options).results, { today }), null);
});
test("spreadsheets: shared, inline and empty cells", async () => {
  const dir = mkdtempSync(join(tmpdir(), "x")), file = join(dir, "a.xlsx");
  const z = (files) => execFileSync("python3", ["-c", `import sys,json,zipfile\nz=zipfile.ZipFile(sys.argv[1],"w",zipfile.ZIP_DEFLATED)\n[z.writestr(k,v) for k,v in json.loads(sys.argv[2]).items()]\nz.close()`, file, JSON.stringify(files)]);
  z({ "xl/sharedStrings.xml": "<sst><si><t>SRV &amp; 1</t></si><si><r><t>Windows </t></r><r><t>Server 2019</t></r></si></sst>", "xl/worksheets/sheet1.xml": '<worksheet><sheetData><row r="1"><c r="A1" t="s"><v>0</v></c><c r="B1" t="s"><v>1</v></c><c r="C1" s="1"/><c r="D1" t="inlineStr"><is><t>17763.8000</t></is></c></row><row r="2"/><row r="3"><c r="A3"><v>20348.4830</v></c></row></sheetData></worksheet>' });
  const b = readFileSync(file);
  assert.equal(await readXlsx(b.buffer.slice(b.byteOffset, b.byteOffset + b.length)), "SRV & 1, Windows Server 2019, , 17763.8000\n20348.4830");
  writeFileSync(file, "no"); await assert.rejects(readXlsx(new ArrayBuffer(40)));
});
