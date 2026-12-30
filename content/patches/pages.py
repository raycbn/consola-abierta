"""Pages made from Microsoft and CISA data: one per Windows Server version, SQL Server, Exchange, Windows 11, the lookup, the RSS feeds and the badges.

Loaded by build-patches.py, which provides "kit" (table, link, wrap, month_name, long_date, NAMES, T).
"""
import html
import json

k = kit  # noqa: F821 - set by build-patches.py
L = lambda lang, es, en: es if lang == "es" else en
VERSION = {i: {"es": f"es/versiones/windows-server-{n}", "en": f"en/lifecycle/windows-server-{n}"} for i, n in k.NAMES.items()}
SQL = {"es": "es/parches-sql-server", "en": "en/sql-server-patches"}
EXCHANGE = {"es": "es/parches-exchange-server", "en": "en/exchange-server-patches"}
CLIENT = {"es": "es/parches-windows-11", "en": "en/windows-11-patches"}
LOOKUP = {"es": "es/buscador-kb-cve", "en": "en/kb-cve-lookup"}
ESU = {"es": "es/recursos/calculadora-esu-windows-server-2016", "en": "en/resources/windows-server-2016-esu-calculator"}
BADGE = "assets/badges/windows-server-{}.svg"
CVE = "https://msrc.microsoft.com/update-guide/vulnerability/"


def ul(items, tag="ul"):
    return f"<{tag}>" + "".join(f"<li>{x}</li>" for x in items) + f"</{tag}>"


def cards(items):
    return '<div class="start-grid">' + "".join(f'<a class="start-card" href="{u}"><strong>{a}</strong><span>{b}</span></a>' for u, a, b in items) + "</div>"


def cve_link(cve, names):
    return f'<a href="{CVE}{cve}" target="_blank" rel="noopener">{cve}</a><br>{html.escape(names[cve][0])}'


def related(lang, skip):
    all_ = [(k.DST, L(lang, "Windows Server", "Windows Server"), L(lang, "Qué instalar este mes en cada versión.", "What to install this month on each version.")),
            (SQL, "SQL Server", L(lang, "Última actualización de seguridad por versión y rama.", "Latest security update by version and branch.")),
            (EXCHANGE, "Exchange Server", L(lang, "Última actualización de seguridad de cada CU.", "Latest security update of each CU.")),
            (CLIENT, "Windows 11", L(lang, "Compilaciones y fallos explotados por versión.", "Builds and exploited flaws by version.")),
            (LOOKUP, L(lang, "Buscador de KB y CVE", "KB and CVE lookup"), L(lang, "Qué corrige y si hay algo más nuevo.", "What it fixes and whether there is something newer."))]
    return f"<h2>{L(lang, 'Otras páginas de parches', 'Other patch pages')}</h2>" + cards([(f"/{d[lang]}/", a, b) for d, a, b in all_ if d is not skip])


def limits(lang, extra=()):
    return f"<h2>{L(lang, 'De dónde sale y qué no cubre', 'Where this comes from and what it does not cover')}</h2>" + ul([
        L(lang, "Los fallos y sus correcciones salen de la <a href=\"https://msrc.microsoft.com/update-guide\" target=\"_blank\" rel=\"noopener\">guía de actualizaciones de seguridad de Microsoft</a>. Los explotados, del <a href=\"https://www.cisa.gov/known-exploited-vulnerabilities-catalog\" target=\"_blank\" rel=\"noopener\">catálogo de CISA</a>.",
          "The flaws and their fixes come from <a href=\"https://msrc.microsoft.com/update-guide\" target=\"_blank\" rel=\"noopener\">Microsoft’s Security Update Guide</a>. The exploited ones, from <a href=\"https://www.cisa.gov/known-exploited-vulnerabilities-catalog\" target=\"_blank\" rel=\"noopener\">CISA’s catalogue</a>."),
        L(lang, "Un programa lo cruza cada día y crea esta página. Nadie revisa las cifras una a una.", "A program matches them every day and creates this page. Nobody reviews the figures one by one."),
        *extra, L(lang, "No hemos instalado estas actualizaciones: pruébalas antes en un equipo poco importante.", "We have not installed these updates: try them first on a machine that matters little.")])


def version_page(data, support, ident, lang):
    s, name = data["servers"][ident], "Windows Server " + k.NAMES[ident]
    p = next(x for x in support["windowsServer"] if x["id"] == ident)
    n, day, long = k.T[lang]["n"], data["version"], lambda d: k.long_date(d, lang)
    secure = [r for r in s["releases"] if r[3]]
    last, dates = secure[-1], {r[0]: r[1] for r in s["releases"]}
    ended, year = p["end"] < day, f"{int(day[:4]) - 1}{day[4:]}"
    recent = sorted(((dates.get(rev, ""), cve, rev) for cve, rev in s["exploited"] if dates.get(rev, "") > year), reverse=True)
    build = f"{s['build']}.{last[0]}"
    facts = [L(lang, f"Última compilación con correcciones de seguridad: <strong><code>{build}</code></strong> ({k.link(last[2])}), del {long(last[1])}.", f"Latest build with security fixes: <strong><code>{build}</code></strong> ({k.link(last[2])}), from {long(last[1])}."),
             (L(lang, f"Sin soporte desde el <strong>{long(p['end'])}</strong>.", f"Out of support since <strong>{long(p['end'])}</strong>.") if ended else L(lang, f"Con soporte hasta el <strong>{long(p['end'])}</strong>.", f"Supported until <strong>{long(p['end'])}</strong>."))
             + (L(lang, f" Con parches de pago (ESU), hasta el {long(p['esuEnd'])}.", f" With paid patches (ESU), until {long(p['esuEnd'])}.") if p.get("esuEnd") else "") + f' <a href="{p["source"]}" target="_blank" rel="noopener">{L(lang, "Ficha oficial", "Official page")}</a>.',
             L(lang, f"En los últimos doce meses, Microsoft ha corregido {n(sum(r[3] for r in secure if r[1] > year))} fallos en esta versión. {len(recent)} están en la lista de explotados de CISA.", f"In the last twelve months Microsoft has fixed {n(sum(r[3] for r in secure if r[1] > year))} flaws in this version. {len(recent)} are on CISA’s exploited list."),
             L(lang, f"El número de compilación empieza siempre por <code>{s['build']}</code>. Lo que cambia con cada parche es lo que va detrás del punto.", f"The build number always starts with <code>{s['build']}</code>. What changes with each patch is the part after the dot.")]
    if p.get("updates"):
        u = p["updates"]
        facts.append(L(lang, f"Para no perder Windows Update en 2027 necesita la <code>{s['build']}.{u['minRevision']}</code> o posterior antes del {long(u['deadline'])}. <a href=\"{u['guide']['es'].replace('https://consolaabierta.com', '')}\">Por qué</a>.",
                       f"To keep Windows Update in 2027 it needs <code>{s['build']}.{u['minRevision']}</code> or later before {long(u['deadline'])}. <a href=\"{u['guide']['en'].replace('https://consolaabierta.com', '')}\">Why</a>."))
    after = sum(r[3] for r in s["releases"])
    rows, total = [], 0
    counts = {}
    for cve, rev in s["exploited"]:
        counts[rev] = counts.get(rev, 0) + 1
    hits = 0
    for rev, date, kb, fixes in reversed(s["releases"]):
        rows.append([date, k.link(kb), f"<code>{s['build']}.{rev}</code>", n(fixes) if fixes else "—", n(total) + (f" ({hits})" if hits else "")])
        total += fixes
        hits += counts.get(rev, 0)
    first = k.month_name(s["releases"][0][1][:7], lang)
    parts = [f"<h2>{L(lang, 'En corto', 'In short')}</h2>" + ul(facts),
             f"<h2>{L(lang, 'Saber qué compilación tienes', 'Find out which build you have')}</h2><p>{L(lang, 'En la ventana de <code>winver</code>, o con PowerShell. Solo lee:', 'In the <code>winver</code> window, or with PowerShell. Read-only:')}</p><div class=\"article-body\"><pre><code>{html.escape(k.CHECK)}</code></pre></div>",
             f"<p>{L(lang, 'Busca tu número en el historial de abajo. La última columna dice cuántos fallos corregidos después te faltan y, entre paréntesis, cuántos se están explotando.', 'Find your number in the history below. The last column says how many flaws fixed later you still have and, in brackets, how many are being exploited.')}</p>"]
    if recent:
        parts.append(f"<h2>{L(lang, 'Fallos explotados corregidos en doce meses', 'Exploited flaws fixed in twelve months')}</h2>" + k.table([L(lang, "Vulnerabilidad", "Vulnerability"), L(lang, "Corregido en", "Fixed in"), L(lang, "Fecha del parche", "Patch date"), "Ransomware"],
                     [[cve_link(c, data["cves"]), f"<code>{s['build']}.{rev}</code>", d, L(lang, "Sí", "Yes") if data["cves"][c][2] else "—"] for d, c, rev in recent]))
    parts.append(f"<h2>{L(lang, 'Todas las compilaciones desde ' + first, 'Every build since ' + first)}</h2>" + k.table([L(lang, "Fecha", "Date"), L(lang, "Actualización", "Update"), L(lang, "Compilación", "Build"), L(lang, "Fallos que corrige", "Flaws it fixes"), L(lang, "Te faltan si te quedas aquí", "Still missing if you stay here")], rows))
    parts.append(f"<h2>{L(lang, 'Enseña el dato en tu web o wiki', 'Show the figure on your site or wiki')}</h2><p>{L(lang, 'Esta imagen se actualiza sola con la última compilación:', 'This image updates itself with the latest build:')}</p><p><img src=\"/{BADGE.format(k.NAMES[ident])}\" width=\"330\" height=\"28\" loading=\"lazy\" alt=\"{name}: {build}\"></p><div class=\"article-body\"><pre><code>"
                 + html.escape(f'<a href="https://consolaabierta.com/{VERSION[ident][lang]}/"><img src="https://consolaabierta.com/{BADGE.format(k.NAMES[ident])}" alt="{name}" width="330" height="28"></a>') + "</code></pre></div>")
    parts.append(limits(lang, [L(lang, f"Cuenta fallos de Windows desde {first}. No incluye SQL Server, Exchange, Office ni .NET.", f"It counts Windows flaws since {first}. SQL Server, Exchange, Office and .NET are not included.")]))
    others = [(f"/{VERSION[i][lang]}/", "Windows Server " + x, L(lang, "Compilaciones y soporte.", "Builds and support.")) for i, x in k.NAMES.items() if i != ident]
    parts.append(f"<h2>{L(lang, 'Siguiente paso', 'Next step')}</h2>" + cards([(L(lang, "/es/comprobador-versiones/", "/en/version-checker/"), L(lang, "Comprueba todos tus servidores", "Check all your servers"), L(lang, "Pega la lista. Gratis.", "Paste the list. Free.")), *others]))
    meta = {"title": L(lang, f"{name}: compilaciones, parches y soporte", f"{name}: builds, patches and support"), "h1": L(lang, f"{name}: última compilación, parches y fin de soporte", f"{name}: latest build, patches and end of support"), "crumb": name, "kicker": k.T[lang]["kicker"],
            "desc": L(lang, f"Última compilación de {name}, fin de soporte, fallos explotados y el historial completo de parches con lo que le falta a cada número.", f"Latest build of {name}, end of support, exploited flaws and the full patch history with what each number is missing."),
            "deck": L(lang, "El historial completo, con lo que le falta a un servidor según el número en el que se quedó.", "The full history, with what a server is missing depending on the number it stopped at.")}
    return k.wrap(lang, VERSION[ident], meta, "\n".join(parts), day)


def sql_page(more, support, lang):
    n, ends = k.T[lang]["n"], {p["id"]: p["end"] for p in support["sqlServer"]}
    rows, history = [], []
    latest = max(b[0][1] for t in more["sql"].values() for b in t.values())
    for v in ("2025", "2022", "2019", "2017"):
        for track in ("CU", "GDR"):
            b = more["sql"][v][track][0]
            rows.append([f"SQL Server {v}", f"CU{b[4]}" if track == "CU" and b[4] else track, k.link(b[2]), f"<code>{b[0]}</code>", k.month_name(b[1], lang), n(b[3])])
        for i in range(5):
            cells = []
            for track in ("CU", "GDR"):
                x = more["sql"][v][track]
                cells.append(f"{k.link(x[i][2])}<br><code>{x[i][0]}</code> ({k.month_name(x[i][1], lang)})" if i < len(x) else "—")
            history.append([f"SQL Server {v}", *cells])
    soon = [L(lang, f"SQL Server {v}: {'sin soporte desde' if ends['sql' + v] < more['version'] else 'con soporte hasta'} el {k.long_date(ends['sql' + v], lang)}.", f"SQL Server {v}: {'out of support since' if ends['sql' + v] < more['version'] else 'supported until'} {k.long_date(ends['sql' + v], lang)}.") for v in ("2025", "2022", "2019", "2017", "2016")]
    hits = sorted({c for t in more["sql"].values() for b in t.values() for x in b for c in x[5]})
    parts = [f"<h2>{L(lang, 'Qué instalar', 'What to install')}</h2><p>{L(lang, 'Última actualización de <strong>seguridad</strong> de cada versión. Datos del ' + k.long_date(more['version'], lang) + '.', 'Latest <strong>security</strong> update of each version. Data from ' + k.long_date(more['version'], lang) + '.')}</p>"
             + k.table([L(lang, "Versión", "Version"), L(lang, "Rama", "Branch"), L(lang, "Actualización", "Update"), L(lang, "Compilación", "Build"), L(lang, "Boletín", "Bulletin"), L(lang, "Fallos que corrige", "Flaws it fixes")], rows),
             f"<h2>{L(lang, '¿GDR o CU?', 'GDR or CU?')}</h2>" + ul([
                 L(lang, "<strong>GDR</strong>: solo seguridad. Es para instancias que nunca han instalado una actualización acumulativa.", "<strong>GDR</strong>: security only. It is for instances that have never installed a cumulative update."),
                 L(lang, "<strong>CU</strong>: seguridad y todo lo demás. Si ya has instalado alguna CU, esta es tu rama y no puedes volver a GDR sin desinstalar.", "<strong>CU</strong>: security and everything else. If you have ever installed a CU, this is your branch and you cannot go back to GDR without uninstalling."),
                 L(lang, "Puede haber una CU más nueva sin correcciones de seguridad: aquí no sale.", "There may be a newer CU without security fixes: it is not shown here.")]),
             f"<h2>{L(lang, 'Saber qué tienes', 'Find out what you have')}</h2><div class=\"article-body\"><pre><code>SELECT SERVERPROPERTY('ProductVersion') AS build,\n       SERVERPROPERTY('ProductUpdateLevel') AS cu,\n       SERVERPROPERTY('ProductUpdateReference') AS kb;</code></pre></div><p>{L(lang, 'Si el número es menor que el de tu rama en la tabla, te falta la actualización.', 'If the number is lower than the one for your branch in the table, the update is missing.')}</p>",
             f"<h2>{L(lang, 'Actualizaciones de seguridad anteriores', 'Earlier security updates')}</h2>" + k.table([L(lang, "Versión", "Version"), "CU", "GDR"], history),
             f"<h2>{L(lang, 'Fin de soporte', 'End of support')}</h2>" + ul(soon)]
    if hits:
        parts.insert(1, f"<h2>{L(lang, 'Explotados', 'Exploited')}</h2>" + ul([cve_link(c, more["cves"]) for c in hits]))
    else:
        parts.insert(1, f"<p>{L(lang, 'CISA no tiene en su lista de explotados ninguno de los fallos de SQL Server corregidos en el último año. Puede cambiar.', 'CISA has none of the SQL Server flaws fixed in the last year on its exploited list. That can change.')}</p>")
    parts += [limits(lang, [L(lang, "El boletín es el mes en el que Microsoft agrupa la mayoría de los fallos de esa actualización. La fecha exacta está en el enlace.", "The bulletin is the month in which Microsoft groups most of the flaws of that update. The exact date is in the link.")]), related(lang, SQL)]
    m = k.month_name(latest, lang)
    return k.wrap(lang, SQL, {"title": L(lang, f"Parches de SQL Server: {m}", f"SQL Server patches: {m}"), "h1": L(lang, f"Parches de seguridad de SQL Server: {m}", f"SQL Server security patches: {m}"), "crumb": L(lang, "Parches de SQL Server", "SQL Server patches"), "kicker": k.T[lang]["kicker"],
                  "desc": L(lang, "Última actualización de seguridad de SQL Server 2025, 2022, 2019 y 2017, en rama CU y GDR, con su compilación y su KB.", "Latest security update for SQL Server 2025, 2022, 2019 and 2017, CU and GDR branches, with build and KB."),
                  "deck": L(lang, "Qué actualización toca en cada versión, según hayas instalado alguna CU o no.", "Which update each version needs, depending on whether you have ever installed a CU.")}, "\n".join(parts), more["version"])


def exchange_page(more, lang):
    n, seen, now, older = k.T[lang]["n"], set(), [], []
    for name, date, build, kb, fixes, hits in more["exchange"]:
        base = " ".join(name.split(" ")[:4])
        row = [name, k.link(kb) if kb else "—", f"<code>{build}</code>", date, n(fixes) if fixes else "—"]
        if fixes and base not in seen:
            seen.add(base)
            now.append(row)
        else:
            older.append(row)
    head = [L(lang, "Versión", "Version"), L(lang, "Actualización", "Update"), L(lang, "Compilación", "Build"), L(lang, "Fecha", "Date"), L(lang, "Fallos que corrige", "Flaws it fixes")]
    hits = sorted({c for x in more["exchange"] for c in x[5]})
    parts = [f"<h2>{L(lang, 'Última actualización de seguridad', 'Latest security update')}</h2><p>{L(lang, 'Datos del ', 'Data from ') + k.long_date(more['version'], lang)}.</p>" + k.table(head, now),
             "<div class=\"callout\"><strong>" + L(lang, "Exchange 2016 y 2019 ya no reciben parches", "Exchange 2016 and 2019 no longer get patches") + "</strong><p>" + L(lang, "Su soporte terminó el 14 de octubre de 2025, y el periodo de parches de pago, el 31 de octubre de 2026. La única versión local con soporte es Exchange Server SE.", "Their support ended on 14 October 2025, and the paid patch period on 31 October 2026. The only on-premises version with support is Exchange Server SE.") + "</p></div>",
             f"<h2>{L(lang, 'Fallos explotados', 'Exploited flaws')}</h2>" + (ul([cve_link(c, more["cves"]) for c in hits]) if hits else f"<p>{L(lang, 'De lo corregido desde octubre de 2025, CISA no tiene nada de Exchange en su lista por ahora.', 'Of what has been fixed since October 2025, CISA has nothing from Exchange on its list so far.')}</p>"),
             f"<h2>{L(lang, 'Saber qué tienes', 'Find out what you have')}</h2><p>{L(lang, 'En la consola de administración de Exchange. Solo lee, y ve también las actualizaciones de seguridad:', 'In the Exchange Management Shell. Read-only, and it also sees security updates:')}</p><div class=\"article-body\"><pre><code>Get-Command ExSetup.exe | ForEach-Object {{ $_.FileVersionInfo.FileVersion }}</code></pre></div>",
             f"<h2>{L(lang, 'Antes de instalar', 'Before you install')}</h2>" + ul([
                 L(lang, "Una actualización de seguridad vale solo para la CU que indica. Si estás en una CU antigua, actualiza primero la CU.", "A security update is only for the CU it names. If you are on an old CU, update the CU first."),
                 L(lang, "Instálala con permisos de administrador y pon antes el servidor en mantenimiento si formas parte de un DAG.", "Install it with administrator rights, and put the server into maintenance first if it is part of a DAG."),
                 L(lang, "Al terminar, pasa <a href=\"https://aka.ms/ExchangeHealthChecker\" target=\"_blank\" rel=\"noopener\">Health Checker</a>, el script de Microsoft que dice qué falta por configurar.", "When you finish, run <a href=\"https://aka.ms/ExchangeHealthChecker\" target=\"_blank\" rel=\"noopener\">Health Checker</a>, Microsoft’s script that says what is still to be configured.")]),
             f"<h2>{L(lang, 'Desde octubre de 2025', 'Since October 2025')}</h2>" + k.table(head, older),
             limits(lang, [L(lang, "Las fechas y los números salen de <a href=\"https://learn.microsoft.com/en-us/exchange/new-features/build-numbers-and-release-dates\" target=\"_blank\" rel=\"noopener\">la lista de compilaciones de Exchange</a>.", "Dates and numbers come from <a href=\"https://learn.microsoft.com/en-us/exchange/new-features/build-numbers-and-release-dates\" target=\"_blank\" rel=\"noopener\">the Exchange build list</a>.")]), related(lang, EXCHANGE)]
    m = k.month_name(max(x[1] for x in more["exchange"] if x[4])[:7], lang)
    return k.wrap(lang, EXCHANGE, {"title": L(lang, f"Parches de Exchange Server: {m}", f"Exchange Server patches: {m}"), "h1": L(lang, f"Parches de seguridad de Exchange Server: {m}", f"Exchange Server security patches: {m}"), "crumb": L(lang, "Parches de Exchange Server", "Exchange Server patches"), "kicker": k.T[lang]["kicker"],
                  "desc": L(lang, "Última actualización de seguridad de Exchange Server SE, 2019 y 2016, con su compilación, su KB y los fallos que corrige.", "Latest security update for Exchange Server SE, 2019 and 2016, with build, KB and the flaws it fixes."),
                  "deck": L(lang, "Qué actualización toca en cada CU y cómo saber cuál tienes.", "Which update each CU needs and how to know which one you have.")}, "\n".join(parts), more["version"])


def client_page(more, support, lang):
    n, ends = k.T[lang]["n"], {p.get("release"): p for p in support["windowsClient"] if p.get("os") == 11 and not p.get("ltsc")}
    now, history, hits = [], [], {}
    month = max(r[1] for c in more["client"].values() for r in c["releases"] if r[3])[:7]
    for v, c in more["client"].items():
        secure = [r for r in c["releases"] if r[3]]
        last, newest, p = secure[-1], c["releases"][-1], ends[v]
        now.append([f"Windows 11 {v}", k.link(last[2]), f"<code>{c['build']}.{last[0]}</code>", last[1], n(sum(r[3] for r in secure if r[1][:7] == month)), f"{p['endPro']} / {p['end']}"])
        if newest[0] != last[0]:
            now[-1][1] += f"<br>{L(lang, 'Posterior, sin seguridad', 'Newer, no security')}: {k.link(newest[2])}"
        revs = {r[0] for r in secure if r[1][:7] == month}
        for cve, rev in c["exploited"]:
            if rev in revs:
                hits.setdefault(cve, []).append(v)
    for ym in sorted({r[1][:7] for c in more["client"].values() for r in c["releases"] if r[3]}, reverse=True)[:12]:
        row = [k.month_name(ym, lang)]
        for c in more["client"].values():
            got = [r for r in c["releases"] if r[1][:7] == ym and r[3]]
            row.append(f"{k.link(got[-1][2])}<br><code>{c['build']}.{got[-1][0]}</code>" if got else "—")
        history.append(row)
    parts = [f"<h2>{L(lang, 'Qué debe tener cada equipo', 'What each device should have')}</h2><p>{L(lang, 'Datos del ', 'Data from ') + k.long_date(more['version'], lang)}.</p>"
             + k.table([L(lang, "Versión", "Version"), L(lang, "Actualización de seguridad", "Security update"), L(lang, "Compilación", "Build"), L(lang, "Fecha", "Date"), L(lang, "Fallos corregidos en el mes", "Flaws fixed this month"), L(lang, "Fin de soporte (Pro / Enterprise)", "End of support (Pro / Enterprise)")], now),
             f"<h2>{L(lang, 'Fallos explotados que se corrigen este mes', 'Exploited flaws fixed this month')}</h2>" + (k.table([L(lang, "Vulnerabilidad", "Vulnerability"), L(lang, "En la lista desde", "Listed since"), "Windows 11"], [[cve_link(c, more["cves"]), more["cves"][c][1], ", ".join(v)] for c, v in sorted(hits.items())]) if hits else f"<p>{L(lang, 'Ninguno por ahora en la lista de CISA.', 'None so far on CISA’s list.')}</p>"),
             f"<h2>{L(lang, 'Comprobarlo en un equipo', 'Check it on a device')}</h2><p>{L(lang, 'En <code>winver</code>, o con PowerShell. Solo lee:', 'In <code>winver</code>, or with PowerShell. Read-only:')}</p><div class=\"article-body\"><pre><code>{html.escape(k.CHECK)}</code></pre></div><p>{L(lang, 'Con hotpatch, el número puede ser más bajo y llevar las mismas correcciones.', 'With hotpatch, the number can be lower and carry the same fixes.')}</p>",
             f"<h2>{L(lang, 'Los últimos meses', 'The last months')}</h2>" + k.table([L(lang, "Mes", "Month"), *(f"{v}" for v in more["client"])], history),
             limits(lang, [L(lang, "Las compilaciones salen de <a href=\"https://learn.microsoft.com/en-us/windows/release-health/windows11-release-information\" target=\"_blank\" rel=\"noopener\">la lista de versiones de Windows 11</a>. Las 23H2 y anteriores ya no tienen soporte.", "The builds come from <a href=\"https://learn.microsoft.com/en-us/windows/release-health/windows11-release-information\" target=\"_blank\" rel=\"noopener\">the Windows 11 release list</a>. 23H2 and earlier are out of support.")]), related(lang, CLIENT)]
    m = k.month_name(month, lang)
    return k.wrap(lang, CLIENT, {"title": L(lang, f"Parches de Windows 11 de {m}", f"Windows 11 patches for {m}"), "h1": L(lang, f"Parches de Windows 11: {m}", f"Windows 11 patches: {m}"), "crumb": L(lang, "Parches de Windows 11", "Windows 11 patches"), "kicker": k.T[lang]["kicker"],
                  "desc": L(lang, f"Qué compilación debe tener Windows 11 26H2, 26H1, 25H2 y 24H2 en {m}, qué KB la instala y qué fallos explotados corrige.", f"Which build Windows 11 26H2, 26H1, 25H2 and 24H2 should have in {m}, which KB installs it and which exploited flaws it fixes."),
                  "deck": L(lang, "La compilación que debe tener cada versión y lo que se está explotando.", "The build each version should have and what is being exploited.")}, "\n".join(parts), more["version"])


def lookup_page(data, lang):
    texts = {"bad": L(lang, "Escribe un KB, como KB5143584, o un CVE, como CVE-2026-105519.", "Enter a KB, such as KB5143584, or a CVE, such as CVE-2026-105519."), "fail": L(lang, "No se han podido cargar los datos. Recarga la página.", "The data could not be loaded. Reload the page."),
             "none": L(lang, "No está en nuestros datos", "Not in our data"), "noneText": L(lang, "Cubrimos Windows Server 2016 a 2025 desde junio de 2021, y Windows 11, SQL Server y Exchange desde octubre de 2025. Que no salga no significa que no exista.", "We cover Windows Server 2016 to 2025 since June 2021, and Windows 11, SQL Server and Exchange since October 2025. If it does not appear, it may still exist."),
             "is": L(lang, "Actualización del {d} para:", "Update from {d} for:"), "fix": L(lang, "corrige {n} fallos", "fixes {n} flaws"), "fix1": L(lang, "corrige 1 fallo", "fixes 1 flaw"), "nofix": L(lang, "sin correcciones de seguridad", "no security fixes"), "newer": L(lang, "Hay una más nueva: {k} ({b}). Instala esa: incluye esta.", "There is a newer one: {k} ({b}). Install that one: it includes this."), "newest": L(lang, "Es la última de seguridad para esta versión.", "It is the latest security one for this version."),
             "in": L(lang, "Corregido en", "Fixed in"), "or": L(lang, "o posterior", "or later"), "not": L(lang, "no consta", "not listed"), "kev": L(lang, "Se está explotando: está en la lista de CISA desde el {d}.", "It is being exploited: on CISA’s list since {d}."), "ran": L(lang, " Se ha usado en ransomware.", " It has been used in ransomware."), "nokev": L(lang, "No está en la lista de explotados de CISA para estos productos. Puede entrar más adelante.", "It is not on CISA’s exploited list for these products. It may be added later."),
             "ms": L(lang, "Ficha de Microsoft", "Microsoft page")}
    last = data["servers"]["ws2022"]["releases"][-1][2]
    recent = sorted(data["cves"].items(), key=lambda x: (x[1][1], x[0]), reverse=True)[0][0]
    content = f"""<form id="find" class="version-check"><label for="q">{L(lang, "KB o CVE", "KB or CVE")}</label><input id="q" class="build-input" autocomplete="off" required placeholder="{last}"><div class="version-actions"><button class="action-button" type="submit">{L(lang, "Buscar", "Search")}</button></div></form>
<p>{L(lang, "Prueba con", "Try")} <a href="#{last}">{last}</a> {L(lang, "o", "or")} <a href="#{recent}">{recent}</a>. {L(lang, "Se busca en tu navegador: no se envía lo que escribes.", "The search runs in your browser: what you type is not sent.")}</p><div id="answer" tabindex="-1" aria-live="polite"></div>
<h2>{L(lang, "Qué contesta", "What it answers")}</h2>{ul([L(lang, "<strong>De un KB:</strong> a qué versión pertenece, su fecha, cuántos fallos corrige y si ya hay una actualización más nueva.", "<strong>For a KB:</strong> which version it is for, its date, how many flaws it fixes and whether there is already a newer update."), L(lang, "<strong>De un CVE:</strong> desde qué compilación está corregido en cada Windows Server, y si se está explotando.", "<strong>For a CVE:</strong> from which build it is fixed on each Windows Server, and whether it is being exploited.")])}
<h2>{L(lang, "Lo último que se está explotando", "The latest being exploited")}</h2><p>{L(lang, "Los diez fallos de Windows Server más recientes en la lista de CISA.", "The ten most recent Windows Server flaws on CISA’s list.")}</p>{k.table([L(lang, "Vulnerabilidad", "Vulnerability"), L(lang, "En la lista desde", "Listed since")], [[cve_link(c, data["cves"]), v[1]] for c, v in sorted(data["cves"].items(), key=lambda x: (x[1][1], x[0]), reverse=True)[:10]])}
<h2>{L(lang, "Actualizaciones recientes", "Recent updates")}</h2>{k.table([L(lang, "Fecha", "Date"), L(lang, "Actualización", "Update"), "Windows Server", L(lang, "Compilación", "Build")], [[r[1], k.link(r[2]), k.NAMES[i], f"<code>{data['servers'][i]['build']}.{r[0]}</code>"] for r, i in sorted(((r, i) for i in k.NAMES for r in data["servers"][i]["releases"] if r[3]), key=lambda x: (x[0][1], x[0][0]), reverse=True)[:12]])}
<h2>{L(lang, "KB, CVE y compilación: qué es cada cosa", "KB, CVE and build: what each one is")}</h2>{ul([L(lang, "<strong>KB</strong>: el artículo de Microsoft de una actualización. Cada versión de Windows tiene el suyo, aunque salgan el mismo día.", "<strong>KB</strong>: the Microsoft article for an update. Each Windows version has its own, even when they come out on the same day."), L(lang, "<strong>CVE</strong>: el identificador de un fallo. Un KB corrige cientos, y un CVE puede arreglarse con varios KB, uno por versión.", "<strong>CVE</strong>: the identifier of a flaw. One KB fixes hundreds, and one CVE may be fixed by several KBs, one per version."), L(lang, "<strong>Compilación</strong>: el número que enseña el servidor. Es lo que de verdad dice si el parche está puesto. <a href=\"/es/numeros-compilacion-windows/\">Traduce la tuya</a>.", "<strong>Build</strong>: the number the server shows. It is what really tells you whether the patch is in. <a href=\"/en/windows-build-numbers/\">Translate yours</a>.")])}
{limits(lang)}{related(lang, LOOKUP)}
<script type="module">
const L = {json.dumps(texts, ensure_ascii=False)}, $ = (id) => document.getElementById(id), out = $("answer"), load = (f) => fetch("/assets/data/" + f + ".json").then((r) => {{ if (!r.ok) throw 0; return r.json(); }});
const el = (tag, text) => {{ const n = document.createElement(tag); if (text) n.textContent = text; return n; }}, put = (t, o) => t.replace(/\\{{(\\w)\\}}/g, (_, x) => o[x]), NAME = {{ ws2016: "Windows Server 2016", ws2019: "Windows Server 2019", ws2022: "Windows Server 2022", ws2025: "Windows Server 2025" }};
let data, fixes;
const link = (text, href) => {{ const a = el("a", text); a.href = href; return a; }};
function kbRows(kb) {{
  const rows = [], add = (product, build, date, n, next) => rows.push({{ product, build, date, n, next }});
  for (const [id, s] of Object.entries(data.e.servers)) for (const r of s.releases) if (r[2] === kb) {{ const last = s.releases.filter((x) => x[3]).at(-1); add(NAME[id], `${{s.build}}.${{r[0]}}`, r[1], r[3], last[0] > r[0] && [last[2], `${{s.build}}.${{last[0]}}`]); }}
  for (const [v, s] of Object.entries(data.p.client)) for (const r of s.releases) if (r[2] === kb) {{ const last = s.releases.filter((x) => x[3]).at(-1); add("Windows 11 " + v, `${{s.build}}.${{r[0]}}`, r[1], r[3], last[0] > r[0] && [last[2], `${{s.build}}.${{last[0]}}`]); }}
  for (const [v, t] of Object.entries(data.p.sql)) for (const [track, list] of Object.entries(t)) for (const [i, r] of list.entries()) if (r[2] === kb) add(`SQL Server ${{v}} (${{track}})`, r[0], r[1], r[3], i > 0 && [list[0][2], list[0][0]]);
  for (const r of data.p.exchange) if (r[3] === kb) {{ const line = r[0].split(" ").slice(0, 4).join(" "), last = data.p.exchange.find((x) => x[3] && x[0].startsWith(line)); add(r[0], r[2], r[1], r[4], last[3] !== kb && [last[3], last[2]]); }}
  return rows;
}}
async function run(q) {{
  const kb = /^(?:kb)?\\s*(\\d{{7}})$/i.exec(q), cve = /^cve-?(\\d{{4}})-?(\\d{{4,7}})$/i.exec(q.replace(/\\s/g, ""));
  if (!kb && !cve) {{ out.replaceChildren(el("p", L.bad)); return; }}
  try {{ data ||= {{ e: await load("exposure"), p: await load("patches") }}; if (cve) fixes ||= await load("fixes"); }} catch {{ out.replaceChildren(el("p", L.fail)); return; }}
  const ul = el("ul"), parts = [];
  if (kb) {{
    const id = "KB" + kb[1], rows = kbRows(id);
    if (rows.length) {{
      parts.push(el("h2", id), el("p", put(L.is, {{ d: rows[0].date }})));
      for (const r of rows) {{ const li = el("li"); li.append(el("strong", r.product), ` · ${{r.build}} · ${{r.n === 1 ? L.fix1 : r.n ? put(L.fix, {{ n: r.n.toLocaleString(document.documentElement.lang) }}) : L.nofix}}. ${{r.next ? put(L.newer, {{ k: r.next[0], b: r.next[1] }}) : L.newest}}`); ul.append(li); }}
      parts.push(ul, link(L.ms, "https://support.microsoft.com/help/" + kb[1]));
    }}
  }} else {{
    const id = `CVE-${{cve[1]}}-${{cve[2]}}`, found = fixes.cves[id], known = data.e.cves[id] || data.p.cves[id];
    const more = Object.entries(data.p.sql).flatMap(([v, t]) => Object.entries(t).flatMap(([k, l]) => l.filter((r) => r[5].includes(id)).map((r) => [`SQL Server ${{v}} (${{k}})`, r[0]]))).concat(data.p.exchange.filter((r) => r[5].includes(id)).map((r) => [r[0], r[2]]));
    if (found || known) {{
      parts.push(el("h2", id));
      if (known) parts.push(el("p", known[0]));
      parts.push(el("p", known ? put(L.kev, {{ d: known[1] }}) + (known[2] ? L.ran : "") : L.nokev));
      if (found) for (const [i, s] of fixes.servers.entries()) {{ const li = el("li"); li.append(el("strong", NAME[s]), found[i] ? `: ${{L.in}} ${{data.e.servers[s].build}}.${{found[i]}} ${{L.or}}` : `: ${{L.not}}`); ul.append(li); }}
      for (const [n, b] of more) {{ const li = el("li"); li.append(el("strong", n), `: ${{L.in}} ${{b}} ${{L.or}}`); ul.append(li); }}
      parts.push(ul, link(L.ms, "{CVE}" + id));
    }}
  }}
  out.replaceChildren(...(parts.length ? parts : [el("h2", L.none), el("p", L.noneText)])); out.focus(); window.caCount?.("uso");
}}
$("find").addEventListener("submit", (e) => {{ e.preventDefault(); run($("q").value.trim()); }});
const fromHash = () => {{ const q = decodeURIComponent(location.hash.slice(1)); if (/^(kb|cve)/i.test(q)) {{ $("q").value = q; run(q); }} }};
addEventListener("hashchange", fromHash); fromHash();
</script>"""
    return k.wrap(lang, LOOKUP, {"title": L(lang, "Buscador de KB y CVE de Windows Server", "KB and CVE lookup for Windows Server"), "h1": L(lang, "¿Qué corrige este KB? ¿Dónde se arregla este CVE?", "What does this KB fix? Where is this CVE fixed?"), "crumb": L(lang, "Buscador de KB y CVE", "KB and CVE lookup"), "kicker": k.T[lang]["kicker"],
                  "desc": L(lang, "Escribe un KB y mira si hay una actualización más nueva. Escribe un CVE y mira desde qué compilación está corregido y si se está explotando.", "Enter a KB and see whether there is a newer update. Enter a CVE and see from which build it is fixed and whether it is being exploited."),
                  "deck": L(lang, "Windows Server, Windows 11, SQL Server y Exchange, con datos oficiales del día.", "Windows Server, Windows 11, SQL Server and Exchange, with the day’s official data.")}, content, data["version"])


def esu_page(data, lang):
    """Cost of extended support for Windows Server 2016. The rates are Azure Arc's public ones: check them before changing the date."""
    opt = [("v", L(lang, "Máquinas virtuales, Standard", "Virtual machines, Standard")), ("s", L(lang, "Servidores físicos, Standard", "Physical servers, Standard")), ("d", L(lang, "Servidores físicos, Datacenter", "Physical servers, Datacenter"))]
    guide = L(lang, "/es/analisis/fin-soporte-windows-server-2016/", "/en/analysis/windows-server-2016-end-of-support/")
    texts = {"bad": L(lang, "Revisa los valores: al menos una máquina y un núcleo.", "Check the values: at least one machine and one core."), "sum": L(lang, "{m} al mes. Se facturan {b} núcleos por máquina{x}.", "{m} a month. {b} cores are billed per machine{x}."), "min": L(lang, ", el mínimo", ", the minimum"), "years": L(lang, ["Hasta el 11 de enero de 2028 (año 1)", "Hasta el 9 de enero de 2029 (año 2)", "Hasta el 8 de enero de 2030 (año 3)"], ["Until 11 January 2028 (year 1)", "Until 9 January 2029 (year 2)", "Until 8 January 2030 (year 3)"])}
    num = lambda name, value, top: f'<input name="{name}" type="number" min="1" max="{top}" value="{value}" inputmode="numeric">'
    content = f"""<form class="esu-calc" id="esu-calc"><label>{L(lang, "Cómo licencias", "How you license")}<select name="m">{"".join(f'<option value="{v}">{t}</option>' for v, t in opt)}</select></label><label>{L(lang, "Número de máquinas", "Number of machines")}{num("n", 10, 100000)}</label><label>{L(lang, "Núcleos por máquina", "Cores per machine")}{num("c", 4, 1024)}</label><output name="o" aria-live="polite">{L(lang, "Activa JavaScript para calcular el coste.", "Turn on JavaScript to calculate the cost.")}</output></form>
<div class="table-wrap"><table class="data-table" tabindex="0"><thead><tr><th scope="col">{L(lang, "Si los mantienes", "If you keep them")}</th><th scope="col">{L(lang, "Coste acumulado", "Accumulated cost")}</th></tr></thead><tbody id="esu-years"></tbody></table></div>
<p class="page-end">{L(lang, 'Estimación en dólares con la <a href="https://prices.azure.com/api/retail/prices?$filter=contains(productName,%27Extended%20Security%20Updates%27)" target="_blank" rel="noopener">tarifa pública de Azure Arc</a> consultada el 28 de diciembre de 2026: 0,007132 USD por núcleo y hora en Standard y 0,041067 en Datacenter. Sin impuestos, descuentos ni Software Assurance. No sirve para licencias por volumen.', 'Estimate in dollars with the <a href="https://prices.azure.com/api/retail/prices?$filter=contains(productName,%27Extended%20Security%20Updates%27)" target="_blank" rel="noopener">public Azure Arc rate</a> read on 28 December 2026: USD 0.007132 per core and hour for Standard and 0.041067 for Datacenter. No taxes, discounts or Software Assurance. Not valid for volume licences.')}</p>
<h2>{L(lang, "Tres reglas que cambian la cuenta", "Three rules that change the figure")}</h2>{ul([L(lang, "<strong>Hay un mínimo.</strong> 8 núcleos por máquina virtual y 16 por servidor físico. Una máquina virtual de 2 núcleos paga 8.", "<strong>There is a minimum.</strong> 8 cores per virtual machine and 16 per physical server. A 2-core virtual machine pays for 8."), L(lang, "<strong>Llegar tarde no ahorra.</strong> Con Azure Arc se paga desde el 12 de enero de 2027, contrates cuando contrates.", "<strong>Being late does not save money.</strong> Through Azure Arc you pay from 12 January 2027, whenever you enrol."), L(lang, "<strong>En Azure también se paga.</strong> Con Windows Server 2012 era gratis allí. Con 2016, no.", "<strong>In Azure you pay too.</strong> With Windows Server 2012 it was free there. With 2016, it is not.")])}
<h2>{L(lang, "Antes de pagar", "Before you pay")}</h2><p>{L(lang, f'La ESU compra tiempo, no arregla el servidor. Mira en <a href="{guide}">la guía de fin de soporte</a> cuándo compensa retirar, sustituir o actualizar.', f'ESU buys time, it does not fix the server. See in <a href="{guide}">the end-of-support guide</a> when it is better to retire, replace or upgrade.')}</p>
<h2>{L(lang, "Fuentes", "Sources")}</h2>{ul(['<a href="https://learn.microsoft.com/en-us/lifecycle/faq/extended-security-updates" target="_blank" rel="noopener">' + L(lang, "Microsoft: preguntas frecuentes sobre la ESU", "Microsoft: ESU FAQ") + "</a>", '<a href="https://learn.microsoft.com/en-us/azure/azure-arc/servers/billing-extended-security-updates" target="_blank" rel="noopener">' + L(lang, "Microsoft: facturación con Azure Arc", "Microsoft: billing through Azure Arc") + "</a>"])}
<h2>{L(lang, "Siguiente paso", "Next step")}</h2>{cards([(guide, L(lang, "Fin de soporte de Windows Server 2016", "Windows Server 2016 end of support"), L(lang, "Cómo decidir servidor a servidor.", "How to decide server by server.")), (f"/{VERSION['ws2016'][lang]}/", "Windows Server 2016", L(lang, "Compilaciones y parches.", "Builds and patches.")), (L(lang, "/es/comprobador-versiones/", "/en/version-checker/"), L(lang, "Comprueba tu lista", "Check your list"), L(lang, "Qué servidores están afectados. Gratis.", "Which servers are affected. Free."))])}
<script>(()=>{{const L={json.dumps(texts, ensure_ascii=False)},f=document.getElementById("esu-calc"),e=f.elements,P={{v:[.007132,8],s:[.007132,16],d:[.041067,16]}},E=[364,728,1092],$=x=>new Intl.NumberFormat("{L(lang, 'es-ES', 'en-GB')}",{{style:"currency",currency:"USD",maximumFractionDigits:0}}).format(x),y=document.getElementById("esu-years");const r=()=>{{const [p,min]=P[e.m.value],n=+e.n.value,c=+e.c.value;if(!(n>=1&&c>=1)){{e.o.textContent=L.bad;y.replaceChildren();return;}}const b=Math.max(c,min);e.o.textContent=L.sum.replace("{{m}}",$(n*b*p*730)).replace("{{b}}",b).replace("{{x}}",b>c?L.min:"");y.replaceChildren(...E.map((d,i)=>{{const tr=document.createElement("tr");for(const t of [L.years[i],$(n*b*p*24*d)]){{const td=document.createElement("td");td.textContent=t;tr.append(td);}}return tr;}}));}};f.addEventListener("input",r);f.addEventListener("submit",x=>x.preventDefault());r();}})();</script>"""
    return k.wrap(lang, ESU, {"title": L(lang, "Calculadora de ESU para Windows Server 2016", "ESU cost calculator for Windows Server 2016"), "h1": L(lang, "Cuánto cuesta la ESU de Windows Server 2016", "What Windows Server 2016 ESU costs"), "crumb": L(lang, "Calculadora de ESU", "ESU calculator"), "kicker": L(lang, "Calculadora gratuita", "Free calculator"),
                  "desc": L(lang, "Calcula el coste de los parches de pago (ESU) de Windows Server 2016 con Azure Arc: por mes y hasta 2028, 2029 y 2030, con los mínimos de núcleos.", "Work out the cost of paid patches (ESU) for Windows Server 2016 through Azure Arc: per month and until 2028, 2029 and 2030, with core minimums."),
                  "deck": L(lang, "Por mes y por cada año que aguantes, con los mínimos de núcleos incluidos.", "Per month and for each year you hold on, with core minimums included.")}, content, "2026-12-29")


def feed(data, lang):
    """The last security releases and the last exploited flaws."""
    items = []
    by = {}
    for ident, name in k.NAMES.items():
        for rev, date, kb, fixes in data["servers"][ident]["releases"][-14:]:
            if fixes:
                by.setdefault(date, []).append(f"Windows Server {name}: {kb}, {data['servers'][ident]['build']}.{rev}")
    for date, rows in by.items():
        items.append((date, "patch-" + date, L(lang, f"Parches de Windows Server del {k.long_date(date, lang)}", f"Windows Server patches of {k.long_date(date, lang)}"), ". ".join(rows) + ".", f"https://consolaabierta.com/{k.DST[lang]}/"))
    for cve, (name, listed, ransom) in sorted(data["cves"].items(), key=lambda x: x[1][1], reverse=True)[:15]:
        items.append((listed, cve, L(lang, f"Se está explotando {cve}: {name}", f"{cve} is being exploited: {name}"), L(lang, "Añadido a la lista de CISA. Mira desde qué compilación está corregido.", "Added to CISA’s list. See from which build it is fixed."), f"https://consolaabierta.com/{LOOKUP[lang]}/#{cve}"))
    import datetime as dt
    stamp = lambda d: dt.datetime.fromisoformat(d).strftime("%a, %d %b %Y 18:00:00 GMT")
    body = "".join(f"<item><title>{html.escape(t)}</title><link>{u}</link><guid isPermaLink=\"false\">{g}-{lang}</guid><pubDate>{stamp(d)}</pubDate><description>{html.escape(x)}</description></item>\n" for d, g, t, x, u in sorted(items, reverse=True)[:25])
    title = L(lang, "Parches y fallos explotados de Windows Server", "Windows Server patches and exploited flaws")
    return f'<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"><channel><title>{title} · Consola Abierta</title><link>https://consolaabierta.com/{k.DST[lang]}/</link><atom:link href="https://consolaabierta.com/{FEED[lang]}" rel="self" type="application/rss+xml"/><description>{title}</description><language>{lang}</language>\n{body}</channel></rss>\n'


FEED = {"es": "es/parches.xml", "en": "en/patches.xml"}


def badge(data, ident):
    s = data["servers"][ident]
    last = [r for r in s["releases"] if r[3]][-1]
    name, value = "Windows Server " + k.NAMES[ident], f"{s['build']}.{last[0]} · {last[1]}"
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="330" height="28" role="img" aria-label="{name}: {value}"><rect width="330" height="28" rx="4" fill="#24566c"/><rect x="160" width="170" height="28" rx="4" fill="#1b2730"/><rect x="160" width="6" height="28" fill="#1b2730"/>'
            f'<g fill="#fff" font-family="Segoe UI,Verdana,Arial,sans-serif" font-size="12" text-anchor="middle"><text x="80" y="18">{name}</text><text x="246" y="18">{value}</text></g></svg>\n')


def build(data):
    root = k.ROOT
    support, more = json.loads((root / "assets/data/support-dates.json").read_text("utf-8")), json.loads((root / "assets/data/patches.json").read_text("utf-8"))
    files = {BADGE.format(n): badge(data, i) for i, n in k.NAMES.items()}
    for lang in ("es", "en"):
        for ident in k.NAMES:
            files[f"{VERSION[ident][lang]}/index.html"] = version_page(data, support, ident, lang)
        files[f"{SQL[lang]}/index.html"] = sql_page(more, support, lang)
        files[f"{EXCHANGE[lang]}/index.html"] = exchange_page(more, lang)
        files[f"{CLIENT[lang]}/index.html"] = client_page(more, support, lang)
        files[f"{LOOKUP[lang]}/index.html"] = lookup_page(data, lang)
        files[f"{ESU[lang]}/index.html"] = esu_page(data, lang)
        files[FEED[lang]] = feed(data, lang)
    return files, [*VERSION.values(), SQL, EXCHANGE, CLIENT, LOOKUP, ESU]
