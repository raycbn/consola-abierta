#!/usr/bin/env python3
"""Find dead external links and outdated PowerShell versions.

Only 404 and 410 count as dead: many sites answer 403 or 429 to automated
requests, so those links are listed for a manual look but do not fail the run.
"""
import json
import os
import re
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from html import unescape
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OWN = ("https://consolaabierta.com", "https://www.linkedin.com/sharing")
AGENT = {"User-Agent": "Mozilla/5.0 (compatible; ConsolaAbiertaLinkCheck/1.0; +https://consolaabierta.com/)"}


def status(url):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=30) as response:
            return response.status
    except urllib.error.HTTPError as error:
        return error.code
    except Exception as error:  # network, TLS or timeout: not proof of a dead link
        return type(error).__name__


def links():
    found = {}
    for folder in ("es", "en"):
        for page in sorted((ROOT / folder).rglob("index.html")):
            for url in re.findall(r'<a\b[^>]*\bhref="(https?://[^"#]+)', page.read_text("utf-8")):
                if not url.startswith(OWN):
                    found.setdefault(unescape(url), page.relative_to(ROOT).as_posix())
    return found


def powershell():
    headers = dict(AGENT, Accept="application/vnd.github+json")
    if os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    url = "https://api.github.com/repos/PowerShell/PowerShell/releases?per_page=50"
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as response:
        tags = [r["tag_name"] for r in json.load(response) if not r["prerelease"]]
    versions = [tuple(map(int, t[1:].split("."))) for t in tags if re.fullmatch(r"v\d+\.\d+\.\d+", t)]
    problems = []
    lts = max(v for v in versions if v[:2] == (7, 6))
    guide = ROOT / "es/analisis/powershell-7-6-migracion-empresarial/index.html"
    if ".".join(map(str, lts)) not in guide.read_text("utf-8"):
        problems.append(f"PowerShell guide does not mention the current 7.6 release, {'.'.join(map(str, lts))}")
    branch = "PowerShell %d.%d" % max(versions)[:2]
    if branch not in (ROOT / "es/versiones/index.html").read_text("utf-8"):
        problems.append(f"Lifecycle page does not list {branch}")
    return problems


def main():
    found = links()
    with ThreadPoolExecutor(8) as pool:
        results = dict(zip(found, pool.map(status, found)))
    problems = []
    for url, code in results.items():
        if code in (404, 410):
            problems.append(f"{code} {url} (first used in {found[url]})")
        elif code != 200:
            print(f"UNVERIFIED {code} {url}")
    try:
        problems += powershell()
    except Exception as error:
        print(f"UNVERIFIED PowerShell releases: {type(error).__name__}")
    print(f"{len(results)} external links checked, {len(problems)} problems")
    for problem in problems:
        print("PROBLEM " + problem)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
