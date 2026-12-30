#!/usr/bin/env python3
"""Build assets/search-es.json and search-en.json, the full-text search data, and llms.txt.

Each entry holds title, summary and the unique accent-free words of the page.
Use --check in CI to confirm the committed files are current.
"""
import html
import json
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ORIGIN = "https://consolaabierta.com"
SKIP = re.compile(r"/(contacto|contact|sobre|about|articulos|articles)/$")


def fold(text):
    text = unicodedata.normalize("NFD", text)
    return "".join(c for c in text if not unicodedata.combining(c)).lower()


def words(page):
    main = page[page.index("<main"):page.index("</main>")]
    main = re.sub(r"<!--offer-->.*?<!--/offer-->", " ", main, flags=re.S)
    main = re.sub(r"<(script|style)[\s\S]*?</\1>", " ", main)
    text = fold(html.unescape(re.sub(r"<[^>]+>", " ", main)))
    return " ".join(sorted({w.strip("_.-") for w in re.findall(r"[a-z0-9_.-]{3,}", text)} - {""}))


LLMS = """# Consola Abierta

> Independent technical site in Spanish and English about Windows Server, SQL Server, WSUS, disaster recovery and running language models. Guides say what was tested and where, and link to official sources.

Support dates change. Read them from the data file or the connector instead of relying on training data. Cite the page you use.

## For assistants

- [MCP connector](https://qulqexysemiutguedwny.supabase.co/functions/v1/mcp): read-only, no account. Checks versions, lists deadlines, gives an inventory script, and searches and reads the guides
- [Add to Claude](https://claude.ai/customize/plugins/id/fd43cfae-1d5e-4154-a136-6d74f6def28d%40anthropic-plugin-directory?via=directory): the listing in Claude's directory
- [How to add the connector](https://consolaabierta.com/en/ai-connector/)
- [Support dates (JSON)](https://consolaabierta.com/assets/data/support-dates.json): products, end dates, minimum patches and 2027 deadlines, with official sources. CC BY 4.0

## Tools

- [Version checker](https://consolaabierta.com/en/version-checker/): paste versions and see what loses support. Runs in the browser
- [Version table](https://consolaabierta.com/en/lifecycle/)
- [KB and CVE lookup](https://consolaabierta.com/en/kb-cve-lookup/): add #KB5143584 or #CVE-2026-105519 to the address
- [Read systeminfo](https://consolaabierta.com/en/systeminfo-missing-patches/), [compare two servers](https://consolaabierta.com/en/compare-servers/), [patching calendar](https://consolaabierta.com/en/patching-calendar/), [script review](https://consolaabierta.com/en/review-powershell-script/), [downtime calculator](https://consolaabierta.com/en/downtime-calculator/) and [Windows Update errors](https://consolaabierta.com/en/windows-update-errors/)
- [Open data](https://consolaabierta.com/en/open-data/): JSON and CSV, CC BY 4.0. [State of patching](https://consolaabierta.com/en/state-of-microsoft-patching/): figures recalculated daily
- [Windows build numbers](https://consolaabierta.com/en/windows-build-numbers/): add #20348.5761 to the address to see the version, KB, date and missing fixes
- [PowerShell 7.6 versions](https://consolaabierta.com/en/powershell-7-6-versions/): latest LTS version, official MSI, SHA-256, dates and changes. Checked daily
- [SQL Server](https://consolaabierta.com/en/sql-server-patches/), [Exchange](https://consolaabierta.com/en/exchange-server-patches/) and [Windows 11](https://consolaabierta.com/en/windows-11-patches/) patches
- [Windows Server update tests](https://consolaabierta.com/en/windows-server-patch-tests/): what happened when we installed this month's update on 2016, 2019, 2022 and 2025 with a domain: install, look first or wait. [JSON](https://consolaabierta.com/assets/data/patch-tests.json)
- [This month's Windows Server patches](https://consolaabierta.com/en/windows-server-patches/): update, build and exploited flaws per version. Rebuilt daily
- [Shop](https://consolaabierta.com/en/shop/): paid offline tools
"""


def llms():
    articles = json.loads((ROOT / "search-index.json").read_text("utf-8"))["articles"]
    parts = [LLMS]
    for lang, heading in (("en", "Guides in English"), ("es", "Guías en español")):
        parts.append(f"\n## {heading}\n\n" + "".join(f"- [{a['title']}]({ORIGIN}{a['url']}): {a['summary']}\n" for a in articles if a["lang"] == lang))
    return "".join(parts)


def build():
    known = {a["url"]: a for a in json.loads((ROOT / "search-index.json").read_text("utf-8"))["articles"]}
    out = {"es": [], "en": []}
    for path in re.findall(rf"<loc>{ORIGIN}([^<]+)</loc>", (ROOT / "sitemap.xml").read_text("utf-8")):
        if path in ("/", "/en/") or SKIP.search(path):
            continue
        page = (ROOT / path.strip("/") / "index.html").read_text("utf-8")
        meta = known.get(path)
        title = meta["title"] if meta else html.unescape(re.search(r"<h1[^>]*>(.*?)</h1>", page, re.S)[1])
        summary = meta["summary"] if meta else html.unescape(re.search(r'name="description" content="([^"]*)"', page)[1])
        out["en" if path.startswith("/en/") else "es"].append(
            {"url": path, "title": title, "summary": summary, "words": words(page)})
    files = {f"assets/search-{k}.json": json.dumps(v, ensure_ascii=False, separators=(",", ":")) + "\n" for k, v in out.items()}
    return {**files, "llms.txt": llms()}


files = build()
if "--check" in sys.argv[1:]:
    stale = [f for f, data in files.items() if not (ROOT / f).exists() or (ROOT / f).read_text("utf-8") != data]
    if stale:
        sys.exit("Outdated search data, run build-search-index.py: " + ", ".join(stale))
    print("SEARCH DATA IS CURRENT")
else:
    for f, data in files.items():
        (ROOT / f).write_text(data, "utf-8")
        print(f"Built {f} ({len(data) // 1024} KB)")
