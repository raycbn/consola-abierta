#!/usr/bin/env python3
"""Build the monthly Windows Server patches pages and the Patch Tuesday calendars from assets/data/exposure.json.

The page skeleton (head, menu, footer) comes from the exploited vulnerabilities pages.
Use --check in CI to confirm the committed files are current.
"""
import datetime as dt
import html
import importlib.util
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
NAMES = {"ws2025": "2025", "ws2022": "2022", "ws2019": "2019", "ws2016": "2016"}
END_2016 = "2027-01-12"
SRC = {"es": "es/vulnerabilidades-explotadas-windows-server", "en": "en/exploited-vulnerabilities-windows-server"}
DST = {"es": "es/parches-windows-server", "en": "en/windows-server-patches"}
ICS = {"es": "assets/resources/martes-de-parches.ics", "en": "assets/resources/patch-tuesday.ics"}
MONTHS = {"es": "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split(),
          "en": "January February March April May June July August September October November December".split()}
T = {
    "es": {
        "title": "Parches de Windows Server de {m}", "h1": "Parches de Windows Server: {m}", "crumb": "Parches de Windows Server", "kicker": "Se actualiza sola · Datos diarios",
        "desc": "Qué actualización instalar en Windows Server 2025, 2022, 2019 y 2016 en {m}, cuántos fallos corrige y cuáles se están explotando.",
        "deck": "Qué instalar en cada versión, cuántos fallos corrige y cuáles se están explotando. Leído de Microsoft y CISA.",
        "short": "En corto", "s1": "Instala en cada servidor la actualización de la primera tabla. Es acumulativa: incluye las de los meses anteriores.",
        "s_exp": "Este mes se corrigen <strong>{n} fallos con explotación confirmada</strong>. No esperes a la próxima ventana en los servidores expuestos.", "s_exp1": "Este mes se corrige <strong>1 fallo con explotación confirmada</strong>. No esperes a la próxima ventana en los servidores expuestos.",
        "s_none": "De lo corregido este mes, CISA no tiene nada en su lista de explotados por ahora. Puede cambiar: esta página se revisa cada día.",
        "s_oob": "Hubo otra actualización después del martes de parches. Si instalaste la del día {d}, no tienes la última.",
        "s_next": "El próximo martes de parches es el <strong>{d}</strong>. <a href=\"/assets/resources/martes-de-parches.ics\">Añade los de los próximos doce meses a tu calendario (.ics)</a>.",
        "s_2016": "<strong>El {d} es también el último día con soporte de Windows Server 2016.</strong> Mira <a href=\"/es/analisis/fin-soporte-windows-server-2016/\">qué hacer con cada servidor</a>.",
        "s_2016b": "Windows Server 2016 está sin soporte. La actualización del 12 de enero de 2027 fue la última incluida; las siguientes son solo para quien paga <a href=\"/es/analisis/fin-soporte-windows-server-2016/\">soporte ampliado (ESU)</a>.",
        "what": "Qué instalar", "when": "Datos del {}.", "h_what": ["Windows Server", "Actualización", "Compilación", "Publicada", "Fallos corregidos en el mes", "Explotados", "Nuestra prueba"], "esu": "solo con ESU",
        "tested": "En «Nuestra prueba» está lo que pasó al instalarla con un dominio en marcha: <a href=\"/es/pruebas-parches-windows-server/\">qué se rompe, qué cambia y cuánto tarda</a>.",
        "known": "Antes de instalar, abre la página oficial de la actualización: ahí publica Microsoft los problemas conocidos y si hace falta otra antes (SSU).",
        "exp": "Fallos explotados que se corrigen", "exp_p": "Están en la lista de CISA de vulnerabilidades con explotación confirmada. Algunos necesitan un rol que tu servidor puede no tener.", "h_exp": ["Vulnerabilidad", "En la lista desde", "Ransomware", "Afecta a Windows Server"], "yes": "Sí",
        "all": "Todo lo publicado este mes", "h_all": ["Fecha", "Windows Server", "Actualización", "Compilación", "Fallos corregidos"], "tuesday": "martes de parches", "later": "fuera de ese día", "nosec": "Ninguno de seguridad",
        "hot": "Con hotpatch, la compilación equivalente a la del martes de parches es más baja: {}.",
        "check": "Comprueba que se ha instalado", "check_p": "Después de reiniciar, compara este número con la compilación de la tabla. Solo lee:",
        "check_q": "Si sale un número menor, falta la actualización o el reinicio. También puedes <a href=\"/es/vulnerabilidades-explotadas-windows-server/\">escribir la compilación y ver qué le falta</a>.",
        "order": "En qué orden", "order_l": ["Un servidor de pruebas o poco importante de cada versión. Espera a ver que las aplicaciones funcionan.", "Los expuestos a internet y los que tengan pendiente un fallo explotado.", "Los controladores de dominio, de uno en uno, comprobando la replicación antes de pasar al siguiente.", "El resto, por grupos. En los clústeres, nodo a nodo.", "Al final, repasa los que no respondieron. Sin dato no significa actualizado."],
        "hist": "Los últimos doce meses", "hist_p": "Última actualización de seguridad de cada mes y, entre paréntesis, los fallos que se corrigieron ese mes.", "month": "Mes",
        "how": "De dónde sale y qué no cubre", "how_l": ["Los fallos por compilación salen de la guía de actualizaciones de seguridad de Microsoft, y las fechas, de <a href=\"https://learn.microsoft.com/en-us/windows/release-health/windows-server-release-info\" target=\"_blank\" rel=\"noopener\">su lista de versiones de Windows Server</a>.", "Un programa lo cruza cada día y crea esta página. Las cifras no las revisa una persona una a una.", "Cuenta los fallos de Windows. No incluye SQL Server, Exchange, Office ni .NET.", "No hemos instalado estas actualizaciones en tu entorno ni en uno parecido: prueba siempre antes."],
        "nextstep": "Siguiente paso", "cards": [("/es/comprobador-versiones/", "Comprueba tu lista", "Pega tus servidores y mira cuáles van por detrás. Gratis."), ("/es/vigilancia/", "Recibe un aviso", "Un correo cuando a tus versiones les falte un fallo explotado nuevo. Gratis."), ("/es/informe-exposicion/", "Informe de exposición · 49 €", "Todos tus servidores en un PDF, comparado con el mes anterior.")],
        "ev": "Martes de parches de Microsoft", "ev_d": "Qué instalar en cada versión: https://consolaabierta.com/es/parches-windows-server/", "n": lambda v: f"{v:,}".replace(",", "."),
    },
    "en": {
        "title": "Windows Server patches for {m}", "h1": "Windows Server patches: {m}", "crumb": "Windows Server patches", "kicker": "Updates itself · Daily data",
        "desc": "Which update to install on Windows Server 2025, 2022, 2019 and 2016 in {m}, how many flaws it fixes and which ones are being exploited.",
        "deck": "What to install on each version, how many flaws it fixes and which ones are being exploited. Read from Microsoft and CISA.",
        "short": "In short", "s1": "Install the update in the first table on each server. It is cumulative: it includes those of earlier months.",
        "s_exp": "This month fixes <strong>{n} flaws with confirmed exploitation</strong>. Do not wait for the next window on exposed servers.", "s_exp1": "This month fixes <strong>1 flaw with confirmed exploitation</strong>. Do not wait for the next window on exposed servers.",
        "s_none": "CISA has nothing fixed this month on its exploited list so far. That can change: this page is reviewed every day.",
        "s_oob": "There was another update after Patch Tuesday. If you installed the one from {d}, you do not have the latest.",
        "s_next": "The next Patch Tuesday is <strong>{d}</strong>. <a href=\"/assets/resources/patch-tuesday.ics\">Add the next twelve months to your calendar (.ics)</a>.",
        "s_2016": "<strong>{d} is also the last day of support for Windows Server 2016.</strong> See <a href=\"/en/analysis/windows-server-2016-end-of-support/\">what to do with each server</a>.",
        "s_2016b": "Windows Server 2016 is out of support. The update of 12 January 2027 was the last one included; later ones are only for those who pay for <a href=\"/en/analysis/windows-server-2016-end-of-support/\">extended support (ESU)</a>.",
        "what": "What to install", "when": "Data from {}.", "h_what": ["Windows Server", "Update", "Build", "Published", "Flaws fixed this month", "Exploited", "Our test"], "esu": "ESU only",
        "tested": "“Our test” is what happened when we installed it with a working domain: <a href=\"/en/windows-server-patch-tests/\">what breaks, what changes and how long it takes</a>.",
        "known": "Before you install, open the official page of the update: Microsoft publishes the known issues there and says whether another one is needed first (SSU).",
        "exp": "Exploited flaws that get fixed", "exp_p": "They are on CISA’s list of vulnerabilities with confirmed exploitation. Some need a role that your server may not have.", "h_exp": ["Vulnerability", "Listed since", "Ransomware", "Affects Windows Server"], "yes": "Yes",
        "all": "Everything published this month", "h_all": ["Date", "Windows Server", "Update", "Build", "Flaws fixed"], "tuesday": "Patch Tuesday", "later": "outside that day", "nosec": "No security fixes",
        "hot": "With hotpatch, the build equivalent to the Patch Tuesday one is lower: {}.",
        "check": "Check that it is installed", "check_p": "After the restart, compare this number with the build in the table. Read-only:",
        "check_q": "If the number is lower, the update or the restart is missing. You can also <a href=\"/en/exploited-vulnerabilities-windows-server/\">enter the build and see what it lacks</a>.",
        "order": "In which order", "order_l": ["One test or low-impact server of each version. Wait until you see that the applications work.", "Those exposed to the internet and those with an exploited flaw pending.", "Domain controllers, one at a time, checking replication before you move to the next.", "The rest, in groups. In clusters, node by node.", "Finally, go back to those that did not answer. No data does not mean updated."],
        "hist": "The last twelve months", "hist_p": "Latest security update of each month and, in brackets, the flaws fixed that month.", "month": "Month",
        "how": "Where this comes from and what it does not cover", "how_l": ["The flaws per build come from Microsoft’s Security Update Guide, and the dates from <a href=\"https://learn.microsoft.com/en-us/windows/release-health/windows-server-release-info\" target=\"_blank\" rel=\"noopener\">its Windows Server release list</a>.", "A program matches them every day and creates this page. Nobody reviews the figures one by one.", "It counts Windows flaws. SQL Server, Exchange, Office and .NET are not included.", "We have not installed these updates in your environment or one like it: always test first."],
        "nextstep": "Next step", "cards": [("/en/version-checker/", "Check your list", "Paste your servers and see which ones are behind. Free."), ("/en/watch/", "Get an alert", "An email when your versions lack the fix for a newly exploited flaw. Free."), ("/en/exposure-report/", "Exposure report · €49", "All your servers in a PDF, compared with last month.")],
        "ev": "Microsoft Patch Tuesday", "ev_d": "What to install on each version: https://consolaabierta.com/en/windows-server-patches/", "n": lambda v: f"{v:,}",
    },
}
TESTS = ROOT / "assets/data/patch-tests.json"  # written by build-patch-tests.py
VERDICT = {"es": {"ok": "Instálalo", "look": "Mira antes", "bad": "Espera", "none": "En curso"}, "en": {"ok": "Install it", "look": "Look first", "bad": "Wait", "none": "Under way"}}
CHECK = "$v = Get-ItemProperty 'HKLM:\\SOFTWARE\\Microsoft\\Windows NT\\CurrentVersion'\n\"$($v.CurrentBuild).$($v.UBR)\""


def patch_tuesday(year, month):
    first = dt.date(year, month, 1)
    return first + dt.timedelta(days=(1 - first.weekday()) % 7 + 7)


def coming(day, count):
    y, m, out = day.year, day.month, []
    while len(out) < count:
        if patch_tuesday(y, m) > day:
            out.append(patch_tuesday(y, m))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def month_name(ym, lang):
    y, m = ym.split("-")
    return f"{MONTHS[lang][int(m) - 1]} de {y}" if lang == "es" else f"{MONTHS[lang][int(m) - 1]} {y}"


def long_date(day, lang):
    day = dt.date.fromisoformat(str(day))
    return f"{day.day} de {MONTHS['es'][day.month - 1]} de {day.year}" if lang == "es" else f"{day.day} {MONTHS['en'][day.month - 1]} {day.year}"


def table(head, rows):
    return ('<div class="table-wrap"><table class="data-table" tabindex="0"><thead><tr>' + "".join(f'<th scope="col">{h}</th>' for h in head) + "</tr></thead><tbody>"
            + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows) + "</tbody></table></div>")


def link(kb):
    if not kb:
        return "—"
    return f'<a href="https://support.microsoft.com/help/{kb[2:]}" target="_blank" rel="noopener">{kb}</a>'


def body(data, lang):
    t, servers = T[lang], data["servers"]
    day = dt.date.fromisoformat(data["version"])
    month = max(r[1] for s in servers.values() for r in s["releases"] if r[3])[:7]
    tuesday = patch_tuesday(*map(int, month.split("-"))).isoformat()
    mine = {i: [r for r in s["releases"] if r[1][:7] == month] for i, s in servers.items()}
    affected = {}
    for i, s in servers.items():
        revs = {r[0] for r in mine[i]}
        for cve, rev in s["exploited"]:
            if rev in revs:
                affected.setdefault(cve, []).append(i)
    tested = {r["kb"]: r for r in json.loads(TESTS.read_text("utf-8"))["results"]} if TESTS.exists() else {}
    verdict = lambda kb: f'<a href="{tested[kb]["url_" + lang]}">{VERDICT[lang][tested[kb]["verdict"]]}</a>' if kb in tested else VERDICT[lang]["none"]
    paid = lambda i, date: f" ({t['esu']})" if i == "ws2016" and date > END_2016 else ""
    what = []
    for i, name in NAMES.items():
        secure = [r for r in mine[i] if r[3]]
        if secure:
            last = secure[-1]
            what.append([name + paid(i, last[1]), link(last[2]), f"<code>{servers[i]['build']}.{last[0]}</code>", last[1], t["n"](sum(r[3] for r in secure)), str(sum(i in v for v in affected.values())), verdict(last[2])])
    short = [t["s1"], t["s_exp1"] if len(affected) == 1 else t["s_exp"].format(n=len(affected)) if affected else t["s_none"]]
    if any(r[3] and r[1] > tuesday for v in mine.values() for r in v):
        short.append(t["s_oob"].format(d=int(tuesday[8:]) if lang == "es" else long_date(tuesday, lang)))
    following = coming(max(day - dt.timedelta(days=1), dt.date.fromisoformat(tuesday)), 1)[0]
    short.append(t["s_next"].format(d=long_date(following, lang)))
    if following.isoformat() == END_2016:
        short.append(t["s_2016"].format(d=long_date(following, lang)))
    elif data["version"] > END_2016:
        short.append(t["s_2016b"])
    out = [f"<h2>{t['short']}</h2><ul>" + "".join(f"<li>{x}</li>" for x in short) + "</ul>",
           f"<h2>{t['what']}</h2><p>{t['when'].format(long_date(data['version'], lang))}</p>" + table(t["h_what"], what) + f"<p>{t['known']}</p><p>{t['tested']}</p>"]
    hot = [f"{NAMES[i]}, <code>{s['build']}.{rev}</code>" for i, s in servers.items() for rev, full in s["hotpatch"] if full in {r[0] for r in mine[i]} and rev != full]
    if hot:
        out.append(f"<p>{t['hot'].format('; '.join(hot))}</p>")
    if affected:
        rows = [[f'<a href="https://msrc.microsoft.com/update-guide/vulnerability/{c}" target="_blank" rel="noopener">{c}</a><br>{html.escape(data["cves"][c][0])}', data["cves"][c][1], t["yes"] if data["cves"][c][2] else "—", ", ".join(NAMES[i] for i in NAMES if i in v)]
                for c, v in sorted(affected.items(), key=lambda x: (not data["cves"][x[0]][2], -len(x[1]), x[0]))]
        out.append(f"<h2>{t['exp']}</h2><p>{t['exp_p']}</p>" + table(t["h_exp"], rows))
    every = sorted(((r[1], i, r) for i in NAMES for r in mine[i]), key=lambda x: (x[0], list(NAMES).index(x[1])))
    out.append(f"<h2>{t['all']}</h2>" + table(t["h_all"], [[f"{d}<br>{t['tuesday'] if d == tuesday else t['later']}", NAMES[i] + paid(i, d), link(r[2]), f"<code>{servers[i]['build']}.{r[0]}</code>", t["n"](r[3]) if r[3] else t["nosec"]] for d, i, r in every]))
    out.append(f"<h2>{t['order']}</h2><ol>" + "".join(f"<li>{x}</li>" for x in t["order_l"]) + "</ol>")
    out.append(f"<h2>{t['check']}</h2><p>{t['check_p']}</p><div class=\"article-body\"><pre><code>{html.escape(CHECK)}</code></pre></div><p>{t['check_q']}</p>")
    months, rows = sorted({r[1][:7] for s in servers.values() for r in s["releases"] if r[3]}, reverse=True)[:12], []
    for ym in months:
        row = [month_name(ym, lang)]
        for i in NAMES:
            got = [r for r in servers[i]["releases"] if r[1][:7] == ym and r[3]]
            row.append(f"{link(got[-1][2])}<br><code>{servers[i]['build']}.{got[-1][0]}</code> ({t['n'](sum(r[3] for r in got))})" if got else "—")
        rows.append(row)
    out.append(f"<h2>{t['hist']}</h2><p>{t['hist_p']}</p>" + table([t["month"], *NAMES.values()], rows))
    out.append(f"<h2>{t['how']}</h2><ul>" + "".join(f"<li>{x}</li>" for x in t["how_l"]) + "</ul>")
    versions = " · ".join(f'<a href="/{"es/versiones" if lang == "es" else "en/lifecycle"}/windows-server-{n}/">{n}</a>' for n in NAMES.values())
    out.append(f"<h2>{'Cada versión, al detalle' if lang == 'es' else 'Each version in detail'}</h2><p>Windows Server {versions}. {'También' if lang == 'es' else 'Also'} " + ("<a href=\"/es/parches-sql-server/\">SQL Server</a>, <a href=\"/es/parches-exchange-server/\">Exchange</a>, <a href=\"/es/parches-windows-11/\">Windows 11</a> y el <a href=\"/es/buscador-kb-cve/\">buscador de KB y CVE</a>. Si usas un lector de noticias, suscríbete al <a href=\"/es/parches.xml\">canal RSS</a>." if lang == "es" else "<a href=\"/en/sql-server-patches/\">SQL Server</a>, <a href=\"/en/exchange-server-patches/\">Exchange</a>, <a href=\"/en/windows-11-patches/\">Windows 11</a> and the <a href=\"/en/kb-cve-lookup/\">KB and CVE lookup</a>. If you use a news reader, subscribe to the <a href=\"/en/patches.xml\">RSS feed</a>.") + "</p>")
    out.append(f"<h2>{t['nextstep']}</h2><div class=\"start-grid\">" + "".join(f'<a class="start-card" href="{u}"><strong>{a}</strong><span>{b}</span></a>' for u, a, b in t["cards"]) + "</div>")
    return month, "\n".join(out)


def wrap(lang, dst, meta, content, modified):
    """A full page: the head, menu and footer of the exploited vulnerabilities page with another body."""
    s = (ROOT / SRC[lang] / "index.html").read_text("utf-8")
    was = {"title": re.search(r"<title>(.*?) \| Consola Abierta</title>", s)[1], "desc": re.search(r'name="description" content="(.*?)"', s)[1], "h1": re.search(r"<h1>(.*?)</h1>", s)[1],
           "crumb": re.search(r'aria-current="page">([^<]*)</span></nav>', s)[1]}
    start, end = s.index('<div class="page-body">'), s.index("</main>")
    head, tail = s[:start], s[end:]
    head = re.sub(r'<div class="kicker">.*?</div>', lambda _: f'<div class="kicker">{meta["kicker"]}</div>', head, count=1)
    head = re.sub(r'<p class="article-deck">.*?</p>', lambda _: f'<p class="article-deck">{meta["deck"]}</p>', head, count=1)
    head = head.replace(f'aria-current="page">{was["crumb"]}</span></nav>', f'aria-current="page">{meta["crumb"]}</span></nav>').replace(f'"name": "{was["crumb"]}"', f'"name": "{meta["crumb"]}"')
    for old, new in ((was["desc"], meta["desc"]), (was["h1"], meta["h1"]), (was["title"], meta["title"])):
        head = head.replace(old, new)
    for l in SRC:
        head = head.replace(f"/{SRC[l]}/", f"/{dst[l]}/")
    head = re.sub(r'"dateModified": "[^"]*"', f'"dateModified": "{modified}"', head)
    own = f"assets/og/tools/{dst[lang].replace('/', '-')}.png"  # drawn by build-og.py
    head = re.sub(r"https://consolaabierta\.com/assets/og/[\w./-]+\.png", f"https://consolaabierta.com/{own if (ROOT / own).exists() else 'assets/og/og-default.png'}", head)
    return head + f'<div class="page-body">\n{content}\n</div>\n' + tail


def page(data, lang):
    t = T[lang]
    month, content = body(data, lang)
    m = month_name(month, lang)
    return wrap(lang, DST, {"title": t["title"].format(m=m), "desc": t["desc"].format(m=m), "h1": t["h1"].format(m=m), "crumb": t["crumb"], "kicker": t["kicker"], "deck": t["deck"]}, content, data["version"])


def calendar(data, lang):
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Consola Abierta//Patch Tuesday//" + lang.upper(), "CALSCALE:GREGORIAN"]
    for day in coming(dt.date.fromisoformat(data["version"][:7] + "-01") - dt.timedelta(days=1), 13):
        lines += ["BEGIN:VEVENT", f"UID:patch-tuesday-{day:%Y%m%d}-{lang}@consolaabierta.com", f"DTSTAMP:{data['version'][:7].replace('-', '')}01T000000Z", f"DTSTART;VALUE=DATE:{day:%Y%m%d}", f"DTEND;VALUE=DATE:{day + dt.timedelta(days=1):%Y%m%d}",
                  "SUMMARY:" + T[lang]["ev"], "DESCRIPTION:" + T[lang]["ev_d"][:52], " " + T[lang]["ev_d"][52:], "TRANSP:TRANSPARENT", "END:VEVENT"]
    return "\r\n".join(lines + ["END:VCALENDAR", ""])


def module(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / f"content/patches/{name}.py")
    loaded = importlib.util.module_from_spec(spec)
    loaded.kit = sys.modules[__name__]
    spec.loader.exec_module(loaded)
    return loaded


def build():
    data = json.loads((ROOT / "assets/data/exposure.json").read_text("utf-8"))
    files = {}
    for lang in SRC:
        files[f"{DST[lang]}/index.html"] = page(data, lang)
        files[ICS[lang]] = calendar(data, lang)
        files[f"{SRC[lang]}/index.html"] = (ROOT / SRC[lang] / "index.html").read_text("utf-8")  # its body comes from build-exposure.py
    extra, routes = module("pages").build(data)
    files.update(extra)
    detail, more_routes, internal = module("detail_pages").build(data)
    files = {f: internal(text, f[:2]) if f.endswith(".html") else text for f, text in files.items()}
    files.update(detail)
    routes += more_routes
    sitemap = (ROOT / "sitemap.xml").read_text("utf-8")
    for dst in [DST, *routes]:
        for lang in ("es", "en"):
            url = f"https://consolaabierta.com/{dst[lang]}/"
            if f"<loc>{url}</loc>" not in sitemap:
                links = "".join(f'<xhtml:link rel="alternate" hreflang="{h}" href="https://consolaabierta.com/{dst[l]}/"/>' for h, l in (("es", "es"), ("en", "en"), ("x-default", "es")))
                sitemap = sitemap.replace("</urlset>", f" <url><loc>{url}</loc><lastmod>{data['version']}</lastmod>{links}</url>\n</urlset>")
            sitemap = re.sub(rf"(<loc>{re.escape(url)}</loc><lastmod>)[^<]*", rf"\g<1>{data['version']}", sitemap)
    return {**files, "sitemap.xml": sitemap}


# build-offers.py adds its block afterwards, so it does not count as a difference.
plain = lambda text: re.sub(r"<!--offer-->.*?<!--/offer-->", "", text, flags=re.S)

if __name__ == "__main__":
    made = build()
    if "--check" in sys.argv[1:]:
        stale = [f for f, text in made.items() if not (ROOT / f).exists() or plain((ROOT / f).read_bytes().decode("utf-8")) != plain(text)]
        sys.exit("Outdated, run build-patches.py: " + ", ".join(stale)) if stale else print("PATCH PAGES ARE CURRENT")
    else:
        for f, text in made.items():
            (ROOT / f).parent.mkdir(parents=True, exist_ok=True)
            (ROOT / f).write_bytes(text.encode("utf-8"))
        print("Built", len(made), "files")
