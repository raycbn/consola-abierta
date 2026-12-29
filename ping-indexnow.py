#!/usr/bin/env python3
"""Tell Bing, Yandex and other IndexNow search engines which pages changed. Google does not use IndexNow.

  python3 ping-indexnow.py <commit before> <commit after>   pages changed between two commits
  python3 ping-indexnow.py                                   pages with the newest date in the sitemap
The key is public by design: search engines read it from the site to confirm the sender owns it.
"""
import json
import re
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ORIGIN = "https://consolaabierta.com"
KEY = next(p.stem for p in ROOT.glob("*.txt") if re.fullmatch(r"[0-9a-f]{32}", p.stem))


def pages(args):
    sitemap = (ROOT / "sitemap.xml").read_text("utf-8")
    entries = re.findall(r"<loc>([^<]+)</loc><lastmod>([^<]+)</lastmod>", sitemap)
    if len(args) == 2 and set(args[0]) != {"0"}:
        diff = subprocess.run(["git", "diff", "--name-only", "--diff-filter=AM", *args], cwd=ROOT, capture_output=True, text=True)
        if diff.returncode == 0:
            changed = {f"{ORIGIN}/{f[:-10]}" for f in diff.stdout.split() if f.endswith("index.html")}
            return [u for u, _ in entries if u in changed]
    newest = max(d for _, d in entries)
    return [u for u, d in entries if d == newest]


def main():
    urls = pages(sys.argv[1:])
    if not urls:
        print("No public pages changed")
        return
    body = json.dumps({"host": "consolaabierta.com", "key": KEY, "keyLocation": f"{ORIGIN}/{KEY}.txt", "urlList": urls}).encode()
    request = urllib.request.Request("https://api.indexnow.org/indexnow", body, {"Content-Type": "application/json; charset=utf-8"})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            print(f"IndexNow answered {response.status} for {len(urls)} pages")
    except urllib.error.HTTPError as error:
        sys.exit(f"IndexNow answered {error.code} for {len(urls)} pages: {error.read()[:300]!r}")
    print("\n".join(urls))


if __name__ == "__main__":
    main()
