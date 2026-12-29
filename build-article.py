#!/usr/bin/env python3
"""Build or refresh one article in both languages from content/<name>/es.md and en.md.

  python3 build-article.py content/ntlm-signing-2027     build that article
  python3 build-article.py --radar                       refresh the home page box and the topic pages

Each file starts with "key: value" lines, then "---", then Markdown.
Running it again replaces the page; the publication date is kept.
It writes the pages and social images and updates the article lists, RSS, sitemap and search data.
Supported Markdown: ## / ### headings, paragraphs, lists, tables, ``` code, links, **bold**, `code`
and callouts ("> **Title** text"). A section heading can end in {#id | short label}.
"""
import datetime
import html
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ORIGIN = "https://consolaabierta.com"
SHELL = {"es": "es/analisis/entra-connect-sync-abril-2027/index.html", "en": "en/analysis/entra-connect-sync-april-2027/index.html"}
NEEDED = ("slug", "title", "h1", "description", "deck", "crumb", "summary", "read", "date", "labels", "topics", "aside", "status", "next")
MONTHS = {"es": "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split(),
          "en": "January February March April May June July August September October November December".split()}
T = {"es": dict(base="/es/analisis/", feed="feed.xml", list="es/articulos/index.html", home="index.html", by="Por Ray Vega", upd="Actualizado", read="de lectura",
                toc="En este análisis", tocl="Contenido del artículo", go="Leer investigación ↗", kick="SIGUIENTE PASO", keep="Continúa tu recorrido", brief="Ficha técnica"),
     "en": dict(base="/en/analysis/", feed="en/feed.xml", list="en/articles/index.html", home="en/index.html", by="By Ray Vega", upd="Updated", read="read",
                toc="In this analysis", tocl="Article contents", go="Read investigation ↗", kick="NEXT STEP", keep="Keep learning", brief="Technical brief")}


def read(f):
    return (ROOT / f).read_text("utf-8")


def write(f, s):
    p = ROOT / f
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(s, "utf-8")


def once(s, pattern, new, flags=re.S):
    out, n = re.subn(pattern, lambda m: new, s, count=1, flags=flags)
    if not n:
        sys.exit(f"Template changed, pattern not found: {pattern[:70]}")
    return out


def long_date(iso, lang):
    y, m, d = map(int, iso.split("-"))
    return f"{d} {MONTHS[lang][m - 1]} {y}"


def inline(s):
    keep = []

    def hold(x):
        keep.append(x)
        return f"\x00{len(keep) - 1}\x00"

    s = re.sub(r"`([^`]+)`", lambda m: hold(f"<code>{html.escape(m[1], False)}</code>"), s)
    s = html.escape(s, False)

    def link(m):
        ext = ' target="_blank" rel="noopener"' if m[2].startswith("http") and not m[2].startswith(ORIGIN) else ""
        return hold(f'<a href="{html.escape(html.unescape(m[2]))}"{ext}>') + m[1] + "</a>"

    s = re.sub(r"\[([^\]]+)\]\(([^)\s]+(?:\([^)\s]*\)[^)\s]*)*)\)", link, s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    while "\x00" in s:
        s = re.sub(r"\x00(\d+)\x00", lambda m: keep[int(m[1])], s)
    return s


def markdown(text):
    out, toc, lines, i, n = [], [], text.strip().split("\n"), 0, 0
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
        elif line.startswith("```"):
            j = i + 1
            while not lines[j].startswith("```"):
                j += 1
            out.append("<pre><code>" + html.escape("\n".join(lines[i + 1:j]), False) + "</code></pre>")
            i = j + 1
        elif line.startswith("### "):
            out.append(f"<h3>{inline(line[4:])}</h3>")
            i += 1
        elif line.startswith("## "):
            m = re.fullmatch(r"## (.+?) \{#([\w-]+) \| (.+)\}", line)
            if not m:
                sys.exit(f"Section heading needs {{#id | label}}: {line}")
            n += 1
            toc.append((m[2], m[3]))
            out.append(f'<h2 id="{m[2]}">{n}. {inline(m[1])}</h2>')
            i += 1
        elif line.startswith("> "):
            m = re.match(r"> \*\*(.+?)\*\* (.+)", line)
            if not m:
                sys.exit(f"Callout needs a bold title: {line}")
            out.append(f'<div class="callout"><strong>{inline(m[1])}</strong><p>{inline(m[2])}</p></div>')
            i += 1
        elif line.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            head, body = rows[0], rows[2:]
            if any(len(r) != len(head) for r in body):
                sys.exit(f"Uneven table: {head}")
            out.append('<table tabindex="0" class="data-table"><thead><tr>' + "".join(f"<th>{inline(c)}</th>" for c in head) + "</tr></thead><tbody>"
                       + "".join("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>" for r in body) + "</tbody></table>")
        elif re.match(r"(- |\d+\. )", line):
            tag = "ul" if line.startswith("- ") else "ol"
            items = []
            while i < len(lines) and re.match(r"(- |\d+\. )", lines[i]):
                items.append(inline(re.sub(r"^(- |\d+\. )", "", lines[i])))
                i += 1
            out.append(f"<{tag}>" + "".join(f"<li>{x}</li>" for x in items) + f"</{tag}>")
        else:
            out.append(f"<p>{inline(line)}</p>")
            i += 1
    page = "\n".join(out)
    # The list under the last heading (sources) uses the reference style.
    if toc and toc[-1][0] == "sources":
        k = page.index('<h2 id="sources"')
        page = page[:k] + re.sub(r"<[uo]l>(.*?)</[uo]l>", r'<ol class="reference-list">\1</ol>', page[k:], count=1, flags=re.S)
        page = re.sub(r"<p>(?=[^<]*(?:<(?!/?p)[^>]*>[^<]*)*</p>$)", '<p class="page-end">', page)
    return page, toc


def load(folder, lang):
    head, body = (folder / f"{lang}.md").read_text("utf-8").split("\n---\n", 1)
    d = dict(line.split(": ", 1) for line in head.strip().split("\n"))
    missing = [k for k in NEEDED if k not in d]
    if missing:
        sys.exit(f"{folder.name}/{lang}.md: missing {', '.join(missing)}")
    if len(d["title"]) > 52:
        sys.exit(f"{lang} title has {len(d['title'])} characters, the maximum is 52")
    if not 90 <= len(d["description"]) <= 160:
        sys.exit(f"{lang} description has {len(d['description'])} characters, use 90 to 160")
    d["updated"] = d.get("updated", d["date"])
    d["url"] = T[lang]["base"] + d["slug"] + "/"
    d["body"], d["toc"] = markdown(body)
    return d


def og(d, lang):
    name = f"{lang}-{d['slug']}.png"
    chrome = next((c for c in ("google-chrome", "chromium", "chromium-browser", "chrome") if shutil.which(c)), None)
    out = ROOT / "assets/og/articles" / name
    if not chrome:
        return name if out.exists() else None
    size = 70 if len(d["h1"]) < 55 else 60 if len(d["h1"]) < 80 else 52
    doc = f"""<!doctype html><meta charset=utf-8><style>*{{box-sizing:border-box}}html,body{{margin:0;width:1200px;height:630px;overflow:hidden}}body{{background:#f4f4f0;color:#1b2730;padding:64px 72px;display:flex;flex-direction:column;justify-content:space-between;border-left:18px solid #24566c}}h1{{font:500 {size}px/1.12 Gelasio,Georgia,serif;letter-spacing:-1.5px;margin:22px 0 0;max-width:1010px}}.k{{font:700 22px Inter,Arial,sans-serif;letter-spacing:2px;text-transform:uppercase;color:#9b563d}}.f{{display:flex;align-items:center;gap:20px;font:600 32px Gelasio,Georgia,serif}}.f svg{{width:62px;height:62px}}.f span{{margin-left:auto;font:500 24px Inter,Arial,sans-serif;color:#5c6870}}</style><div><div class=k>{html.escape(d['labels'])}</div><h1>{html.escape(d['h1'])}</h1></div><div class=f>{read('assets/brand.svg')}Consola Abierta<span>consolaabierta.com</span></div>"""
    with tempfile.TemporaryDirectory() as tmp:
        page = Path(tmp) / "og.html"
        page.write_text(doc, "utf-8")
        subprocess.run([chrome, "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={tmp}/p",
                        "--window-size=1200,900", f"--screenshot={tmp}/og.png", page.as_uri()], check=True, capture_output=True, timeout=90)
        from PIL import Image
        Image.open(f"{tmp}/og.png").convert("RGB").crop((0, 0, 1200, 630)).quantize(64).save(out, optimize=True)
    return name


def page(d, other, lang):
    t, s = T[lang], read(SHELL[lang])
    old, alt = re.search(r'rel="canonical" href="([^"]+)"', s)[1], "en" if lang == "es" else "es"
    old_alt = re.search(rf'hreflang="{alt}" href="([^"]+)"', s)[1]
    url, esc = ORIGIN + d["url"], html.escape
    s = s.replace(old_alt, ORIGIN + other["url"]).replace(old, url)
    s = s.replace(f'href="{old_alt[len(ORIGIN):]}" lang=', f'href="{other["url"]}" lang=')
    s = once(s, r"<title>.*?</title>", f"<title>{esc(d['title'])} | Consola Abierta</title>")
    s = once(s, r'<meta name="description" content="[^"]*">', f'<meta name="description" content="{esc(d["description"])}">')
    s = once(s, r'<meta property="og:title" content="[^"]*">', f'<meta property="og:title" content="{esc(d["h1"])}">')
    s = once(s, r'<meta property="og:description" content="[^"]*">', f'<meta property="og:description" content="{esc(d["description"])}">')
    image = f"{ORIGIN}/assets/og/" + (f"articles/{d['og']}" if d["og"] else "og-default.png")
    s = once(s, r'<meta property="og:image" content="[^"]*">', f'<meta property="og:image" content="{image}">')
    j = lambda v: json.dumps(v, ensure_ascii=False)
    s = once(s, r'"headline": "[^\n]*",', f'"headline": {j(d["h1"])},')
    s = once(s, r'"description": "[^\n]*",', f'"description": {j(d["description"])},')
    s = once(s, r'"datePublished": "[^"]*"', f'"datePublished": "{d["date"]}"')
    s = once(s, r'"dateModified": "[^"]*"', f'"dateModified": "{d["updated"]}"')
    s = once(s, r'"image": \[[^\]]*\]', f'"image": [{j(image)}]')
    s = once(s, r'("position": 3,\s*"name": )"[^\n]*"', f'"position": 3,\n      "name": {j(d["crumb"])}')
    s = once(s, r'(?<=</a> / )[^</]+</div>\s*<div class="kicker">[^<]*</div>\s*<h1>.*?</h1>\s*<p class="article-deck">.*?</p>\s*<div class="article-meta">.*?</div>\s*<div class="status-line">.*?</div>',
             f'{esc(d["crumb"])}</div><div class="kicker">{esc(d["labels"])}</div><h1>{esc(d["h1"], False)}</h1><p class="article-deck">{inline(d["deck"])}</p>'
             f'<div class="article-meta"><span>{t["by"]}</span><span>{long_date(d["date"], lang)}</span>'
             + (f'<span>{t["upd"]} {long_date(d["updated"], lang)}</span>' if d["updated"] != d["date"] else "")
             + f'<span>{esc(d["read"])} {t["read"]}</span></div><div class="status-line">{esc(d["status"])}</div>')
    s = once(s, r'<nav class="toc".*?</nav>', f'<nav class="toc" aria-label="{t["tocl"]}"><div class="toc-title">{t["toc"]}</div><ol>'
             + "".join(f'<li><a href="#{i}">{esc(x)}</a></li>' for i, x in d["toc"]) + "</ol></nav>")
    cards = "".join(f'<div class="article-continuity-card"><p class="article-continuity-label">{esc(a)}</p><h3><a href="{u}">{esc(b)}</a></h3><p>{esc(c)}</p></div>'
                    for a, b, u, c in (x.split(" | ") for x in d["next"].split(" || ")))
    s = once(s, r'<article class="article-body">.*?</article>', '<article class="article-body">' + d["body"]
             + f'<section class="article-continuity" aria-label="{t["keep"]}"><div class="article-continuity-head"><span class="article-continuity-kicker">{t["kick"]}</span><h2>{t["keep"]}</h2></div>'
             f'<div class="article-continuity-grid">{cards}</div></section></article>')
    s = once(s, r'<aside class="article-aside">.*?</aside>', f'<aside class="article-aside"><div class="toc-title">{t["brief"]}</div>'
             + "".join(f"<p><strong>{esc(a)}</strong><br>{esc(b)}</p>" for a, b in (x.split(" = ") for x in d["aside"].split(" | "))) + "</aside>")
    write(d["url"].strip("/") + "/index.html", s)


def lists(d, lang):
    t, esc, url = T[lang], html.escape, d["url"]
    data = json.loads(read("search-index.json"))
    entry = {"labels": d["labels"], "lang": lang, "title": d["h1"], "url": url, "summary": d["summary"], "topics": d["topics"].split(), "date": d["date"], "read": d["read"]}
    known = [a["url"] for a in data["articles"]]
    if url in known:
        data["articles"][known.index(url)] = entry
    else:
        data["articles"].insert(0, entry)
    data["generated"] = max(d["updated"], str(data["generated"]))
    write("search-index.json", json.dumps(data, ensure_ascii=False, indent=2) + "\n")

    s, short = read(t["list"]), long_date(d["date"], lang).split()
    s = re.sub(rf'<article class="archive-card"(?:(?!</article>).)*?href="{url}".*?</article>\n?', "", s, flags=re.S)
    card = (f'<article class="archive-card" data-archive-card data-topic="{d["topics"]}"><div class="archive-meta">{esc(d["labels"]).upper().replace("&AMP;", "&amp;")} <span>{short[0]} {short[1][:3].upper()} {short[2]}</span></div>'
            f'<h2><a href="{url}">{esc(d["h1"], False)}</a></h2><p>{esc(d["summary"], False)}</p><div class="archive-foot"><span>{esc(d["read"])}</span><a class="text-link" href="{url}">{t["go"]}</a></div></article>\n')
    k = s.index('<article class="archive-card"')
    s = s[:k] + card + s[k:]
    m = re.search(r'"mainEntity": (\{\s*"@type": "ItemList".*?\n  \})', s, re.S)
    items = json.loads(m[1])
    rows = [x["item"] for x in items["itemListElement"] if x["item"]["@id"] != ORIGIN + url]
    rows.insert(0, {"@id": ORIGIN + url, "name": d["h1"]})
    items.update(numberOfItems=len(rows), itemListElement=[{"@type": "ListItem", "position": i, "item": r} for i, r in enumerate(rows, 1)])
    write(t["list"], s[:m.start(1)] + json.dumps(items, ensure_ascii=False, indent=2).replace("\n", "\n  ") + s[m.end(1):])

    s = read(t["feed"])
    s = re.sub(rf"    <item>(?:(?!</item>).)*?<link>{ORIGIN}{url}</link>.*?</item>\n", "", s, flags=re.S)
    stamp = datetime.datetime.fromisoformat(d["date"] + "T09:00:00+00:00").strftime("%a, %d %b %Y %H:%M:%S +0000")
    item = (f"    <item>\n      <title>{esc(d['h1'], False)}</title>\n      <link>{ORIGIN}{url}</link>\n      <guid isPermaLink=\"true\">{ORIGIN}{url}</guid>\n"
            f"      <pubDate>{stamp}</pubDate>\n      <description>{esc(d['summary'], False)}</description>\n      <category>{esc(d['crumb'], False)}</category>\n    </item>\n")
    s = s.replace("    <item>\n", item + "    <item>\n", 1)
    built = datetime.datetime.now(datetime.timezone.utc).strftime("%a, %d %b %Y %H:%M:%S +0000")
    write(t["feed"], once(s, r"<lastBuildDate>.*?</lastBuildDate>", f"<lastBuildDate>{built}</lastBuildDate>"))


def sitemap(pair):
    s = read("sitemap.xml")
    links = "".join(f'<xhtml:link rel="alternate" hreflang="{h}" href="{ORIGIN}{pair[k]["url"]}"/>' for h, k in (("es", "es"), ("en", "en"), ("x-default", "es")))
    for lang in ("es", "en"):
        d = pair[lang]
        s = re.sub(rf"\s*<url><loc>{ORIGIN}{d['url']}</loc>.*?</url>", "", s, flags=re.S)
        s = s.replace("</urlset>", f" <url><loc>{ORIGIN}{d['url']}</loc><lastmod>{d['updated']}</lastmod>{links}</url>\n</urlset>")
    write("sitemap.xml", re.sub(r"</url> <url>", "</url>\n <url>", s))


def radar():
    """The newest four articles, linked from each home page so readers and crawlers find them."""
    articles = json.loads(read("search-index.json"))["articles"]
    for lang in ("es", "en"):
        t = T[lang]
        new = sorted((a for a in articles if a["lang"] == lang), key=lambda a: a["date"], reverse=True)[:4]
        notes = ""
        for a in new:
            day, month, year = long_date(a["date"], lang).split()
            notes += (f'<div class="aside-note"><div class="date">{day} {month[:3].upper()} {year} · {html.escape(a["labels"]).upper().replace("&AMP;", "&amp;")}</div>'
                      f'<h2><a href="{a["url"]}">{html.escape(a["title"], False)}</a></h2></div>')
        s = read(t["home"])
        m = re.search(r'(<aside class="hero-aside"><div class="aside-label">[^<]*</div>).*?(</aside>)', s, re.S)
        write(t["home"], s[:m.end(1)] + notes + s[m.start(2):])


def topic_pages():
    """List on each topic page the newest articles it does not already recommend by hand."""
    articles = json.loads(read("search-index.json"))["articles"]
    for lang, f, topic, title in (("es", "es/especialidades/windows-sql-powershell/index.html", "systems-infrastructure", "Lo más reciente"),
                                  ("en", "en/topics/windows-sql-powershell/index.html", "systems-infrastructure", "Latest"),
                                  ("es", "es/especialidades/resilience-recovery/index.html", "resilience-recovery", "Lo más reciente"),
                                  ("en", "en/topics/resilience-recovery/index.html", "resilience-recovery", "Latest")):
        s = re.sub(r"<!-- latest -->.*?<!-- /latest -->", "", read(f), flags=re.S)
        new = [a for a in articles if a["lang"] == lang and a["topics"][0] == topic and f'href="{a["url"]}"' not in s]
        new = sorted(new, key=lambda a: a["date"], reverse=True)[:10]
        if new:
            cards = "".join(f'<a class="start-card" href="{a["url"]}"><strong>{html.escape(a["title"], False)}</strong><span>{html.escape(a["summary"], False)}</span></a>' for a in new)
            block = f'<!-- latest --><div class="page-body"><h2>{title}</h2><div class="start-grid">{cards}</div></div><!-- /latest -->'
            i = s.index("</article></div>", s.index('<div class="archive-list">')) + len("</article></div>")
            s = s[:i] + block + s[i:]
        write(f, s)


def main():
    args = sys.argv[1:]
    if not args:
        sys.exit(__doc__)
    for arg in args:
        if arg == "--radar":
            continue
        folder = ROOT / arg
        pair = {lang: load(folder, lang) for lang in ("es", "en")}
        for lang, other in (("es", "en"), ("en", "es")):
            pair[lang]["og"] = og(pair[lang], lang)
        for lang, other in (("es", "en"), ("en", "es")):
            page(pair[lang], pair[other], lang)
            lists(pair[lang], lang)
            print(f"Built {pair[lang]['url']} ({len(re.sub('<[^>]+>', ' ', pair[lang]['body']).split())} words)")
        sitemap(pair)
    radar()
    topic_pages()
    subprocess.run([sys.executable, str(ROOT / "build-search-index.py")], check=True)


if __name__ == "__main__":
    main()
