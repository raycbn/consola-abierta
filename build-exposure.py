#!/usr/bin/env python3
"""Build assets/data/exposure.json: which known vulnerabilities a Windows Server build still has.

Sources, all public and official:
- Microsoft Security Update Guide (CVRF): the build that fixes each CVE.
- Windows Server release information: date and KB of each build, and hotpatch builds.
- CISA Known Exploited Vulnerabilities: which CVEs have confirmed exploitation.

It also builds assets/data/workstations.json (the same for Windows 10 and 11), assets/data/patches.json (Windows 11, SQL Server and Exchange security updates) and assets/data/fixes.json (lookup by CVE).

connector/exposure-fixes.json keeps what was read from Microsoft, so a daily run only reads what changed.
Use --check in CI: it validates the committed file without the network.
"""
import html
import json
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT, FIXES = ROOT / "assets/data/exposure.json", ROOT / "connector/exposure-fixes.json"
MORE, LOOKUP, MORE_FIXES = ROOT / "assets/data/patches.json", ROOT / "assets/data/fixes.json", ROOT / "connector/more-fixes.json"
API = "https://api.msrc.microsoft.com/cvrf/v3.0/"
RELEASES_10 = "https://learn.microsoft.com/en-us/windows/release-health/release-information"
RELEASES_11 = "https://learn.microsoft.com/en-us/windows/release-health/windows11-release-information"
EXCHANGE = "https://learn.microsoft.com/en-us/exchange/new-features/build-numbers-and-release-dates"
RELEASES = "https://learn.microsoft.com/en-us/windows/release-health/windows-server-release-info"
KEV = "https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json"
SERVERS = {"14393": "ws2016", "17763": "ws2019", "20348": "ws2022", "26100": "ws2025"}
CLIENTS = {"26300": "26H2", "28000": "26H1", "26200": "25H2", "26100": "24H2"}
WORK, WORK_FIXES = ROOT / "assets/data/workstations.json", ROOT / "connector/workstation-fixes.json"
WORKSTATIONS = {"26300": "Windows 11 26H2", "28000": "Windows 11 26H1", "26200": "Windows 11 25H2", "26100": "Windows 11 24H2", "22631": "Windows 11 23H2", "19045": "Windows 10 22H2", "19044": "Windows 10 LTSC 2021"}
SQL = {"17": "2025", "16": "2022", "15": "2019", "14": "2017"}
SINCE_MORE = "2025-10"  # Enough for the last twelve months.
SINCE = "2021-06-08"  # From this date Microsoft gives the fixed build of practically every CVE.


def fetch(url):
    run = subprocess.run(["curl", "-fsSL", "-m", "300", "--retry", "4", "--retry-delay", "5", "-H", "Accept: application/json, text/html", url], capture_output=True)
    if run.returncode:
        sys.exit(f"{url}: {run.stderr.decode()[:200]}")
    return run.stdout.decode("utf-8")


def read_more(doc, ident, store):
    names = {p["ProductID"]: p["Value"] for p in doc["ProductTree"]["FullProductName"]}
    for v in doc.get("Vulnerability", []):
        for r in v.get("Remediations", []):
            if r.get("Type") != 2 or r.get("SubType") != "Security Update":
                continue
            fixed, kb = r.get("FixedBuild") or "", (r.get("Description") or {}).get("Value") or ""
            for product in r.get("ProductID", []):
                name = names.get(product, "")
                client = re.fullmatch(r"10\.0\.(\d+)\.(\d+)", fixed)
                sql = re.fullmatch(r"(1[4-7])\.0\.\d{4}\.\d+", fixed)
                exchange = re.fullmatch(r"15\.0?[12]\.\d+\.\d+", fixed)
                if client and client[1] in CLIENTS and re.fullmatch(r"Windows 11 version \w+ for x64-based Systems", name, re.I):
                    seen = store["client"].setdefault(client[1], {})
                    seen[v["CVE"]] = min(int(client[2]), seen.get(v["CVE"], 10**9))
                elif sql and name.startswith("Microsoft SQL Server") and kb.isdigit():
                    track = "GDR" if "GDR" in name else "CU"
                    cu = re.search(r"CU ?(\d+)", name)
                    entry = store["sql"].setdefault(SQL[sql[1]], {}).setdefault(track, {}).setdefault(fixed, {"kb": kb, "cu": int(cu[1]) if cu else None, "cves": {}})
                    entry["cves"].setdefault(v["CVE"], ident)
                elif exchange and name.startswith("Microsoft Exchange Server") and kb.isdigit():
                    build = ".".join(str(int(x)) for x in fixed.split("."))
                    entry = store["exchange"].setdefault(build, {"kb": kb, "cves": {}})
                    entry["cves"].setdefault(v["CVE"], ident)


def read_releases_11():
    page, out = fetch(RELEASES_11), {b: [] for b in CLIENTS}
    for text in re.findall(r"<table[\s\S]*?</table>", page):
        rows = [[html.unescape(re.sub(r"<[^>]+>", "", c)).strip() for c in re.findall(r"<t[dh][^>]*>([\s\S]*?)</t[dh]>", r)] for r in re.findall(r"<tr[\s\S]*?</tr>", text)]
        if rows[0][:4] == ["Servicing option", "Update type", "Availability date", "Build"]:
            for _, kind, date, build, kb in rows[1:]:
                base, rev = build.split(".")
                if base in out:
                    out[base].append([int(rev), date, kb, kind[-1:] if not kind.endswith("OOB") else "OOB"])
    return {b: sorted(r) for b, r in out.items()}


def read_exchange():
    page, out = fetch(EXCHANGE), []
    months = "January February March April May June July August September October November December".split()
    for text in re.findall(r"<table[\s\S]*?</table>", page):
        for row in re.findall(r"<tr[\s\S]*?</tr>", text):
            c = [html.unescape(re.sub(r"<[^>]+>", "", x)).strip() for x in re.findall(r"<td[^>]*>([\s\S]*?)</td>", row)]
            date = re.fullmatch(r"(\w+) (\d+), (\d{4})", c[1]) if len(c) >= 4 else None
            if date and re.match(r"Exchange Server (SE|2019|2016)\b", c[0]) and date[1] in months:
                out.append([c[0], f"{date[3]}-{months.index(date[1]) + 1:02d}-{int(date[2]):02d}", ".".join(str(int(x)) for x in c[3].split("."))])
    return sorted(set(map(tuple, out)), key=lambda x: (x[1], x[0]), reverse=True)


def build_more(store, releases, exchange, kev, version):
    exploited = {v["cveID"]: v for v in kev["vulnerabilities"]}
    out, used = {"version": version, "client": {}, "sql": {}, "exchange": []}, set()
    for base, name in CLIENTS.items():
        by = {}
        for cve, rev in store["client"].get(base, {}).items():
            by.setdefault(rev, []).append(cve)
        hits = [[cve, rev] for rev, cves in sorted(by.items()) for cve in cves if cve in exploited]
        used.update(c for c, _ in hits)
        out["client"][name] = {"build": int(base), "releases": [[rev, date, kb, len(by.get(rev, [])), kind] for rev, date, kb, kind in releases[base] if date >= "2025-10"], "exploited": hits}
    for version_name, tracks in store["sql"].items():
        for track, builds in tracks.items():
            rows = []
            for build, e in builds.items():
                months = list(e["cves"].values())
                top = max(set(months), key=lambda m: (months.count(m), m))
                stamp = f"{top[:4]}-{['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'].index(top[5:8]) + 1:02d}"
                hits = sorted(c for c in e["cves"] if c in exploited)
                used.update(hits)
                rows.append([build, stamp, "KB" + e["kb"], len(e["cves"]), e["cu"], hits])
            out["sql"].setdefault(version_name, {})[track] = sorted(rows, key=lambda r: [int(x) for x in r[0].split(".")], reverse=True)[:12]
    for name, date, build in exchange:
        e = store["exchange"].get(build)
        hits = sorted(c for c in e["cves"] if c in exploited) if e else []
        used.update(hits)
        if date >= "2025-10":
            out["exchange"].append([name, date, build, "KB" + e["kb"] if e else None, len(e["cves"]) if e else 0, hits])
    out["cves"] = {c: [re.sub(r"^Microsoft (Windows )?|(?: Vulnerability)$", "", exploited[c]["vulnerabilityName"]), exploited[c]["dateAdded"], exploited[c]["knownRansomwareCampaignUse"] == "Known"] for c in sorted(used)}
    return out


def validate_more(more, lookup):
    assert all(len(more["client"][v]["releases"]) > 5 for v in CLIENTS.values()), "Windows 11"
    assert all(sum(r[3] for r in more["client"][v]["releases"]) > 300 for v in ("25H2", "24H2")), "Windows 11 fixes"
    assert all(more["sql"][v]["GDR"] and more["sql"][v]["CU"] for v in SQL.values()), "SQL Server"
    assert len(more["exchange"]) > 10 and any(r[4] for r in more["exchange"]), "Exchange"
    assert len(lookup["cves"]) > 5000, "lookup"


def read_document(ident, fixes, doc=None):
    doc = doc or json.loads(fetch(API + "cvrf/" + ident))
    names = {p["ProductID"]: p["Value"] for p in doc["ProductTree"]["FullProductName"]}
    for v in doc.get("Vulnerability", []):
        for r in v.get("Remediations", []):
            build = re.fullmatch(r"10\.0\.(\d+)\.(\d+)", r.get("FixedBuild") or "")
            if r.get("Type") != 2 or r.get("SubType") != "Security Update" or not build or build[1] not in SERVERS:
                continue
            if not any(names.get(p, "").startswith("Windows Server") for p in r.get("ProductID", [])):
                continue
            # The first build that fixes it. Later ones contain it, because updates are cumulative.
            seen = fixes[build[1]]
            seen[v["CVE"]] = min(int(build[2]), seen.get(v["CVE"], 10**9))


def read_workstations(doc, fixes):
    names = {p["ProductID"]: p["Value"] for p in doc["ProductTree"]["FullProductName"]}
    for v in doc.get("Vulnerability", []):
        for r in v.get("Remediations", []):
            build = re.fullmatch(r"10\.0\.(\d+)\.(\d+)", r.get("FixedBuild") or "")
            if r.get("Type") != 2 or r.get("SubType") != "Security Update" or not build or build[1] not in WORKSTATIONS:
                continue
            # x64 only: the few flaws that affect just 32-bit or Arm devices are left out.
            if any(re.fullmatch(r"Windows 1[01] version \w+ for x64-based Systems", names.get(p, ""), re.I) for p in r.get("ProductID", [])):
                seen = fixes[build[1]]
                seen[v["CVE"]] = min(int(build[2]), seen.get(v["CVE"], 10**9))


def build_workstations(fixes, kev):
    pages = [read_releases(url, WORKSTATIONS) for url in (RELEASES_10, RELEASES_11)]
    builds, hot = ({b: {**pages[0][i][b], **pages[1][i][b]} for b in WORKSTATIONS} for i in (0, 1))
    # Some fixes name a build that was never published for that version: the next one carries them.
    fixes = {b: {c: min((k for k in builds[b] if k >= rev), default=rev) for c, rev in fixes[b].items()} for b in WORKSTATIONS}
    data = build(fixes, builds, hot, kev, {b: b for b in WORKSTATIONS})
    ends = {b: {} for b in WORKSTATIONS}
    for p in json.loads((ROOT / "assets/data/support-dates.json").read_text("utf-8"))["windowsClient"]:
        if str(p["build"]) in ends:
            ends[str(p["build"])].update({"ltsc": p["end"]} if p.get("ltsc") else {"enterprise": p["end"], "pro": p.get("endPro", p["end"])})
    out = {"version": data["version"], "since": SINCE, "about": "https://consolaabierta.com/en/open-data/", "sources": [data["sources"][0], RELEASES_10, RELEASES_11, data["sources"][2]],
           "workstations": {b: {"name": WORKSTATIONS[b], "ends": ends[b], **x} for b, x in data["servers"].items()}, "cves": data["cves"]}
    return out


def validate_workstations(data):
    assert list(data["workstations"]) == list(WORKSTATIONS), "workstations"
    for b, s in data["workstations"].items():
        revs = [r[0] for r in s["releases"]]
        assert len(revs) > 5 and revs == sorted(revs) and s["ends"], b
        assert sum(r[3] for r in s["releases"]) > 100, f"{b}: too few fixes"
        assert all(c in data["cves"] for c, _ in s["exploited"]), b


def read_releases(url=RELEASES, wanted=SERVERS):
    page, builds, hot = fetch(url), {b: {} for b in wanted}, {b: {} for b in wanted}
    for table in re.findall(r"<table[\s\S]*?</table>", page):
        rows = [[html.unescape(re.sub(r"<[^>]+>", "", c)).strip() for c in re.findall(r"<t[dh][^>]*>([\s\S]*?)</t[dh]>", r)] for r in re.findall(r"<tr[\s\S]*?</tr>", table)]
        if rows[0][:4] == ["Servicing option", "Update type", "Availability date", "Build"]:
            for _, kind, date, build, kb in rows[1:]:
                base, rev = build.split(".")
                if base in builds:
                    builds[base][int(rev)] = [date, kb, kind]
        elif rows[0][:5] == ["Month", "Update type", "Type", "Availability date", "Build"]:
            for _, _, kind, date, build, _ in rows[1:]:
                base, rev = build.split(".")
                if kind == "Hotpatch" and base in hot:
                    hot[base][int(rev)] = date
    return builds, hot


def build(fixes, builds, hot, kev, names=SERVERS):
    exploited = {v["cveID"]: v for v in kev["vulnerabilities"]}
    servers, used = {}, {}
    for base, ident in names.items():
        by_rev, known = {}, sorted(builds[base])
        for cve, rev in fixes[base].items():
            by_rev.setdefault(rev, []).append(cve)
        releases = [[rev, builds[base][rev][0], builds[base][rev][1], len(by_rev.get(rev, []))] for rev in known if builds[base][rev][0] >= SINCE]
        hits = sorted(([rev, cve] for rev, cves in by_rev.items() for cve in cves if cve in exploited and rev >= releases[0][0]))
        used.update({cve: exploited[cve] for _, cve in hits})
        # A hotpatch has a lower number than that month's full update, with the same security fixes.
        same = [[rev, max(r for r in known if builds[base][r][0] <= date)] for rev, date in sorted(hot[base].items())]
        servers[ident] = {"build": int(base), "releases": releases, "exploited": [[c, r] for r, c in hits], "hotpatch": same}
    cves = {c: [re.sub(r"^Microsoft (Windows )?|(?: Vulnerability)$", "", v["vulnerabilityName"]), v["dateAdded"], v["knownRansomwareCampaignUse"] == "Known"] for c, v in sorted(used.items())}
    return {"version": kev["catalogVersion"].replace(".", "-"), "since": SINCE, "about": "https://consolaabierta.com/en/exploited-vulnerabilities-windows-server/",
            "sources": ["https://msrc.microsoft.com/update-guide", RELEASES, "https://www.cisa.gov/known-exploited-vulnerabilities-catalog"], "servers": servers, "cves": cves}


def validate(data):
    assert len(data["cves"]) > 60, "too few exploited CVEs"
    for ident, s in data["servers"].items():
        revs = [r[0] for r in s["releases"]]
        assert len(revs) > 15 and revs == sorted(revs), ident
        assert sum(r[3] for r in s["releases"]) > 500, f"{ident}: too few fixes"
        assert all(c in data["cves"] for c, _ in s["exploited"]), ident


PAGES = {"es": "es/vulnerabilidades-explotadas-windows-server", "en": "en/exploited-vulnerabilities-windows-server"}
NAMES = {"ws2025": "2025", "ws2022": "2022", "ws2019": "2019", "ws2016": "2016"}
T = {
    "es": {"now": "Situación hoy", "when": "Datos del {}.", "h1": ["Windows Server", "Última compilación", "Fecha", "Actualización", "Fallos explotados corregidos en 12 meses"],
           "grow": "Cuánto se acumula sin parchear", "growp": "Correcciones que le faltan hoy a un servidor cuyo último parche es de hace…, y entre paréntesis cuántas son de fallos explotados.", "ago": "Último parche hace", "months": ["1 mes", "3 meses", "6 meses", "12 meses", "24 meses"],
           "last": "Los últimos fallos explotados", "lastp": "Los más recientes en la lista de CISA que afectan a Windows Server, con la compilación que los corrige.", "h3": ["Vulnerabilidad", "En la lista desde", "2025", "2022", "2019", "2016"], "na": "No consta"},
    "en": {"now": "Where things stand today", "when": "Data from {}.", "h1": ["Windows Server", "Latest build", "Date", "Update", "Exploited flaws fixed in 12 months"],
           "grow": "How much piles up without patching", "growp": "Fixes missing today on a server whose last patch is from … ago, and in brackets how many are for exploited flaws.", "ago": "Last patch", "months": ["1 month ago", "3 months ago", "6 months ago", "12 months ago", "24 months ago"],
           "last": "The latest exploited flaws", "lastp": "The most recent ones on CISA’s list that affect Windows Server, with the build that fixes them.", "h3": ["Vulnerability", "Listed since", "2025", "2022", "2019", "2016"], "na": "Not listed"},
}


def table(head, rows):
    return ('<div class="table-wrap"><table class="data-table" tabindex="0"><thead><tr>' + "".join(f'<th scope="col">{h}</th>' for h in head) + "</tr></thead><tbody>"
            + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows) + "</tbody></table></div>")


def back(day, months):
    y, m, d = map(int, day.split("-"))
    m -= months
    while m < 1:
        y, m = y - 1, m + 12
    return f"{y}-{m:02d}-{min(d, 28):02d}"


def block(data, lang):
    t, servers, day = T[lang], data["servers"], data["version"]
    n = (lambda v: f"{v:,}".replace(",", ".")) if lang == "es" else (lambda v: f"{v:,}")
    now, grow = [], []
    for ident, name in NAMES.items():
        s, last = servers[ident], [r for r in servers[ident]["releases"] if r[3]][-1]
        dates = {r[0]: r[1] for r in s["releases"]}
        now.append([name, f"<code>{s['build']}.{last[0]}</code>", last[1], last[2], sum(dates.get(r, "") >= back(day, 12) for _, r in s["exploited"])])
    for months, label in zip((1, 3, 6, 12, 24), t["months"]):
        row = [label]
        for ident in NAMES:
            s, limit = servers[ident], back(day, months)
            if s["releases"][0][1] > limit:
                row.append("—")
                continue
            own = max(r[0] for r in s["releases"] if r[1] <= limit)
            row.append(f"{n(sum(r[3] for r in s['releases'] if r[0] > own))} ({sum(r > own for _, r in s['exploited'])})")
        grow.append(row)
    fixed = {ident: dict(map(tuple, s["exploited"])) for ident, s in servers.items()}
    recent = sorted(data["cves"].items(), key=lambda x: (x[1][1], x[0]), reverse=True)[:15]
    rows = [[f'<a href="https://msrc.microsoft.com/update-guide/vulnerability/{c}" target="_blank" rel="noopener">{c}</a><br>{html.escape(v[0])}', v[1]]
            + [f"<code>{servers[i]['build']}.{fixed[i][c]}</code>" if c in fixed[i] else t["na"] for i in NAMES] for c, v in recent]
    return (f"<h2>{t['now']}</h2><p>{t['when'].format(day)}</p>" + table(t["h1"], now) + f"<h2>{t['grow']}</h2><p>{t['growp']}</p>" + table([t["ago"], *NAMES.values()], grow)
            + f"<h2>{t['last']}</h2><p>{t['lastp']}</p>" + table(t["h3"], rows))


def write_pages(data):
    sitemap = (ROOT / "sitemap.xml").read_text("utf-8")
    for lang, folder in PAGES.items():
        path = ROOT / folder / "index.html"
        page = path.read_text("utf-8")
        page = re.sub(r"<!-- exposure:start -->[\s\S]*?<!-- exposure:end -->", lambda _: f"<!-- exposure:start -->{block(data, lang)}<!-- exposure:end -->", page)
        page = re.sub(r'"dateModified": "[^"]*"', f'"dateModified": "{data["version"]}"', page)
        path.write_text(page, "utf-8")
        sitemap = re.sub(rf"(<loc>https://consolaabierta.com/{folder}/</loc><lastmod>)[^<]*", rf"\g<1>{data['version']}", sitemap)
    (ROOT / "sitemap.xml").write_text(sitemap, "utf-8")


if "--check" in sys.argv[1:]:
    validate(json.loads(OUT.read_text("utf-8")))
    validate_more(json.loads(MORE.read_text("utf-8")), json.loads(LOOKUP.read_text("utf-8")))
    validate_workstations(json.loads(WORK.read_text("utf-8")))
    sys.exit(print("EXPOSURE DATA IS VALID"))
store = json.loads(FIXES.read_text("utf-8")) if FIXES.exists() else {"documents": {}, "fixes": {b: {} for b in SERVERS}}
if "--pages" in sys.argv[1:]:
    write_pages(json.loads(OUT.read_text("utf-8")))
    sys.exit()
extra = json.loads(MORE_FIXES.read_text("utf-8")) if MORE_FIXES.exists() else {"documents": {}, "client": {}, "sql": {}, "exchange": {}}
work = json.loads(WORK_FIXES.read_text("utf-8")) if WORK_FIXES.exists() else {"documents": {}, "fixes": {b: {} for b in WORKSTATIONS}}
for doc in json.loads(fetch(API + "updates"))["value"]:
    text = None
    if doc["InitialReleaseDate"] >= "2021-06" and work["documents"].get(doc["ID"]) != doc["CurrentReleaseDate"]:
        text = json.loads(fetch(API + "cvrf/" + doc["ID"]))
        read_workstations(text, work["fixes"])
        work["documents"][doc["ID"]] = doc["CurrentReleaseDate"]
        WORK_FIXES.write_text(json.dumps(work, separators=(",", ":"), sort_keys=True) + "\n", "utf-8")
    if doc["InitialReleaseDate"] >= SINCE_MORE and extra["documents"].get(doc["ID"]) != doc["CurrentReleaseDate"]:
        text = text or json.loads(fetch(API + "cvrf/" + doc["ID"]))
        read_more(text, doc["ID"], extra)
        extra["documents"][doc["ID"]] = doc["CurrentReleaseDate"]
        MORE_FIXES.write_text(json.dumps(extra, separators=(",", ":"), sort_keys=True) + "\n", "utf-8")
    if doc["InitialReleaseDate"] >= "2021-01" and store["documents"].get(doc["ID"]) != doc["CurrentReleaseDate"]:
        read_document(doc["ID"], store["fixes"], text)
        store["documents"][doc["ID"]] = doc["CurrentReleaseDate"]
        print("Read", doc["ID"], flush=True)
        FIXES.write_text(json.dumps(store, separators=(",", ":"), sort_keys=True) + "\n", "utf-8")
kev = json.loads(fetch(KEV))
data = build(store["fixes"], *read_releases(), kev)
more = build_more(extra, read_releases_11(), read_exchange(), kev, data["version"])
bases = list(SERVERS)
lookup = {"version": data["version"], "servers": [SERVERS[b] for b in bases], "cves": {c: [store["fixes"][b].get(c, 0) for b in bases] for c in sorted(set().union(*(store["fixes"][b] for b in bases)))}}
clients = build_workstations(work["fixes"], kev)
validate(data)
validate_more(more, lookup)
validate_workstations(clients)
WORK.write_text(json.dumps(clients, ensure_ascii=False, separators=(",", ":")) + "\n", "utf-8")
MORE.write_text(json.dumps(more, ensure_ascii=False, separators=(",", ":")) + "\n", "utf-8")
LOOKUP.write_text(json.dumps(lookup, separators=(",", ":")) + "\n", "utf-8")
OUT.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n", "utf-8")
write_pages(data)
print(f"Built exposure.json ({OUT.stat().st_size // 1024} KB), {len(data['cves'])} exploited CVEs")
