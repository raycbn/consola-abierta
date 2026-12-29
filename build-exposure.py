#!/usr/bin/env python3
"""Build assets/data/exposure.json: which known vulnerabilities a Windows Server build still has.

Sources, all public and official:
- Microsoft Security Update Guide (CVRF): the build that fixes each CVE.
- Windows Server release information: date and KB of each build, and hotpatch builds.
- CISA Known Exploited Vulnerabilities: which CVEs have confirmed exploitation.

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
API = "https://api.msrc.microsoft.com/cvrf/v3.0/"
RELEASES = "https://learn.microsoft.com/en-us/windows/release-health/windows-server-release-info"
KEV = "https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json"
SERVERS = {"14393": "ws2016", "17763": "ws2019", "20348": "ws2022", "26100": "ws2025"}
SINCE = "2021-06-08"  # From this date Microsoft gives the fixed build of practically every CVE.


def fetch(url):
    run = subprocess.run(["curl", "-fsSL", "-m", "300", "--retry", "4", "--retry-delay", "5", "-H", "Accept: application/json, text/html", url], capture_output=True)
    if run.returncode:
        sys.exit(f"{url}: {run.stderr.decode()[:200]}")
    return run.stdout.decode("utf-8")


def read_document(ident, fixes):
    doc = json.loads(fetch(API + "cvrf/" + ident))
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


def read_releases():
    page, builds, hot = fetch(RELEASES), {b: {} for b in SERVERS}, {b: {} for b in SERVERS}
    for table in re.findall(r"<table[\s\S]*?</table>", page):
        rows = [[html.unescape(re.sub(r"<[^>]+>", "", c)).strip() for c in re.findall(r"<t[dh][^>]*>([\s\S]*?)</t[dh]>", r)] for r in re.findall(r"<tr[\s\S]*?</tr>", table)]
        if rows[0][:4] == ["Servicing option", "Update type", "Availability date", "Build"]:
            for _, kind, date, build, kb in rows[1:]:
                base, rev = build.split(".")
                builds[base][int(rev)] = [date, kb, kind]
        elif rows[0][:5] == ["Month", "Update type", "Type", "Availability date", "Build"]:
            for _, _, kind, date, build, _ in rows[1:]:
                base, rev = build.split(".")
                if kind == "Hotpatch":
                    hot[base][int(rev)] = date
    return builds, hot


def build(fixes, builds, hot, kev):
    exploited = {v["cveID"]: v for v in kev["vulnerabilities"]}
    servers, used = {}, {}
    for base, ident in SERVERS.items():
        by_rev, known = {}, sorted(builds[base])
        for cve, rev in fixes[base].items():
            by_rev.setdefault(rev, []).append(cve)
        releases = [[rev, builds[base][rev][0], builds[base][rev][1], len(by_rev.get(rev, []))] for rev in known if builds[base][rev][0] >= SINCE]
        hits = sorted(([rev, cve] for rev, cves in by_rev.items() for cve in cves if cve in exploited and rev >= releases[0][0]))
        used.update({cve: exploited[cve] for _, cve in hits})
        # A hotpatch has a lower number than that month's full update, with the same security fixes.
        same = [[rev, max(r for r in known if builds[base][r][0] <= date)] for rev, date in sorted(hot[base].items())]
        servers[ident] = {"build": int(base), "releases": releases, "exploited": [[c, r] for r, c in hits], "hotpatch": same}
    names = {c: [re.sub(r"^Microsoft (Windows )?|(?: Vulnerability)$", "", v["vulnerabilityName"]), v["dateAdded"], v["knownRansomwareCampaignUse"] == "Known"] for c, v in sorted(used.items())}
    return {"version": kev["catalogVersion"].replace(".", "-"), "since": SINCE, "about": "https://consolaabierta.com/en/exploited-vulnerabilities-windows-server/",
            "sources": ["https://msrc.microsoft.com/update-guide", RELEASES, "https://www.cisa.gov/known-exploited-vulnerabilities-catalog"], "servers": servers, "cves": names}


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
    sys.exit(print("EXPOSURE DATA IS VALID"))
store = json.loads(FIXES.read_text("utf-8")) if FIXES.exists() else {"documents": {}, "fixes": {b: {} for b in SERVERS}}
if "--pages" in sys.argv[1:]:
    write_pages(json.loads(OUT.read_text("utf-8")))
    sys.exit()
for doc in json.loads(fetch(API + "updates"))["value"]:
    if doc["InitialReleaseDate"] >= "2021-01" and store["documents"].get(doc["ID"]) != doc["CurrentReleaseDate"]:
        read_document(doc["ID"], store["fixes"])
        store["documents"][doc["ID"]] = doc["CurrentReleaseDate"]
        print("Read", doc["ID"], flush=True)
        FIXES.write_text(json.dumps(store, separators=(",", ":"), sort_keys=True) + "\n", "utf-8")
data = build(store["fixes"], *read_releases(), json.loads(fetch(KEV)))
validate(data)
OUT.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n", "utf-8")
write_pages(data)
print(f"Built exposure.json ({OUT.stat().st_size // 1024} KB), {len(data['cves'])} exploited CVEs")
