#!/usr/bin/env python3
"""Build the open data: CSV files, support badges, the table to embed, and the pages about them (data, state of support, brand).

Everything comes from assets/data. Use --check in CI to confirm the committed files are current.
"""
import csv
import datetime as dt
import html
import importlib.util
import io
import json
import re
import statistics
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("patches", ROOT / "build-patches.py")
k = importlib.util.module_from_spec(spec)
sys.modules["patches"] = k
spec.loader.exec_module(k)
detail = k.module("detail_pages")
L = lambda lang, es, en: es if lang == "es" else en
PAGES = {"data": {"es": "es/datos-abiertos", "en": "en/open-data"}, "state": {"es": "es/estado-parches-microsoft", "en": "en/state-of-microsoft-patching"}, "brand": {"es": "es/marca", "en": "en/brand"}, "found": {"es": "es/hallazgos", "en": "en/findings"}}
GROUPS = ("windowsServer", "sqlServer", "powershell", "dotnet", "windowsClient", "products")
SITE = "https://consolaabierta.com/"
read = lambda name: json.loads((ROOT / f"assets/data/{name}.json").read_text("utf-8"))


def ul(items):
    return "<ul>" + "".join(f"<li>{x}</li>" for x in items) + "</ul>"


def code(text):
    return f'<div class="article-body"><pre><code>{html.escape(text)}</code></pre></div>'


def cards(items):
    return '<div class="start-grid">' + "".join(f'<a class="start-card" href="{u}"><strong>{a}</strong><span>{b}</span></a>' for u, a, b in items) + "</div>"


def to_csv(rows):
    out = io.StringIO()
    csv.writer(out, lineterminator="\n").writerows(rows)
    return out.getvalue()


badge_left = lambda p: max(110, 14 + round(len(p["name"]) * 6.9))


def support_badge(p, day):
    end = p["end"]
    text, colour = ("Supported", "#2f6f4e") if not end else (f"Ended {end}", "#a63a22") if end < day else (f"Until {end}", "#8a5a00" if end < f"{int(day[:4]) + 1}{day[4:]}" else "#2f6f4e")
    left = badge_left(p)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{left + 130}" height="28" role="img" aria-label="{html.escape(p["name"])}: {text}"><rect width="{left + 130}" height="28" rx="4" fill="{colour}"/><rect width="{left}" height="28" rx="4" fill="#1b2730"/><rect x="{left - 6}" width="6" height="28" fill="#1b2730"/>'
            f'<g fill="#fff" font-family="Segoe UI,Verdana,Arial,sans-serif" font-size="12" text-anchor="middle"><text x="{left / 2:g}" y="18">{html.escape(p["name"])}</text><text x="{left + 65}" y="18">{text}</text></g></svg>\n')


EMBED = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex"><title>Microsoft support dates</title>
<style>:root{color-scheme:light dark}body{margin:0;font:15px/1.45 system-ui,sans-serif;color:light-dark(#1b2730,#e8ecea);background:light-dark(#fff,#151c20)}table{width:100%;border-collapse:collapse}th,td{padding:8px 10px;text-align:left;border-bottom:1px solid light-dark(#d5dad6,#36434a)}p{margin:8px 10px;font-size:13px}a{color:light-dark(#24566c,#8cc3db)}.out{color:light-dark(#a63a22,#f0a08c);font-weight:600}</style></head>
<body><main><table><thead><tr id="head"></tr></thead><tbody id="rows"></tbody></table><p id="by"></p></main>
<script>
const q=new URLSearchParams(location.search),es=q.get("lang")==="es",groups={"windows-server":"windowsServer","sql-server":"sqlServer",powershell:"powershell",dotnet:"dotnet",windows:"windowsClient",others:"products"},key=groups[q.get("product")]||"windowsServer",cell=(t,x,c)=>{const n=document.createElement(t);n.textContent=x;if(c)n.className=c;return n;};
document.documentElement.lang=es?"es":"en";
fetch("/assets/data/support-dates.json").then(r=>r.json()).then(d=>{const now=new Date().toISOString().slice(0,10);
document.getElementById("head").append(...(es?["Producto","Fin de soporte"]:["Product","End of support"]).map(x=>{const n=cell("th",x);n.scope="col";return n;}));
document.getElementById("rows").append(...d[key].map(p=>{const tr=document.createElement("tr"),end=p.end||(es?"Con soporte":"Supported"),out=p.end&&p.end<now;tr.append(cell("td",p.name),cell("td",end+(out?(es?" · sin soporte":" · ended"):""),out?"out":""));return tr;}));
const a=cell("a",es?"Consola Abierta: datos abiertos":"Consola Abierta: open data");a.href=es?"https://consolaabierta.com/es/datos-abiertos/":"https://consolaabierta.com/en/open-data/";a.target="_blank";document.getElementById("by").append((es?"Actualizado el ":"Updated ")+d.version+". ",a);}).catch(()=>{document.getElementById("by").textContent=es?"No se han podido cargar los datos.":"The data could not be loaded.";});
</script></body></html>
"""


def data_page(support, lang):
    day, everything = support["version"], [p for g in GROUPS for p in support[g]]
    files = [("support-dates.json", L(lang, "Fechas de soporte, mínimos y fechas límite de 2027", "Support dates, minimums and 2027 deadlines")), ("support-dates.csv", L(lang, "Las mismas fechas, para Excel", "The same dates, for Excel")), ("exposure.json", L(lang, "Compilaciones de Windows Server y fallos explotados desde 2021", "Windows Server builds and exploited flaws since 2021")),
             ("windows-server-builds.csv", L(lang, "Cada compilación de Windows Server con su KB, fecha y fallos que corrige", "Each Windows Server build with its KB, date and flaws fixed")), ("exploited-windows-server.csv", L(lang, "Fallos explotados, con la compilación que los corrige", "Exploited flaws, with the build that fixes them")), ("workstations.json", L(lang, "Lo mismo para Windows 10 y 11 (64 bits, x64)", "The same for Windows 10 and 11 (64-bit, x64)")), ("patches.json", "Windows 11, SQL Server, Exchange"), ("powershell.json", L(lang, "Versiones de PowerShell con su SHA-256", "PowerShell versions with SHA-256"))]
    frame = f'<iframe src="{SITE}assets/embed/support.html?product=windows-server&lang={lang}" title="{L(lang, "Fin de soporte de Windows Server", "Windows Server end of support")}" width="100%" height="360" style="border:0" loading="lazy"></iframe>'
    some = [p for p in everything if p["id"] in ("ws2016", "ws2019", "sql2017", "ps7.4", "w11-24h2", "ex2019")]
    content = f"""<h2>{L(lang, "Archivos", "Files")}</h2><p>{L(lang, f"Datos del {k.long_date(day, lang)}. Se revisan cada día; las fechas de soporte, cuando Microsoft las cambia.", f"Data from {k.long_date(day, lang)}. Reviewed every day; support dates, when Microsoft changes them.")}</p>{k.table([L(lang, "Archivo", "File"), L(lang, "Qué contiene", "What it contains")], [[f'<a href="/assets/data/{f}">{f}</a>', t] for f, t in files])}
<h2>{L(lang, "Licencia y cómo citarlos", "Licence and how to cite them")}</h2><p>{L(lang, "Licencia", "Licence")} <a href="https://creativecommons.org/licenses/by/4.0/{"deed.es" if lang == "es" else ""}" rel="license noopener" target="_blank">CC BY 4.0</a>: {L(lang, "puedes usarlos, cambiarlos y venderlos dentro de tu producto si enlazas la fuente. Las fechas originales son de Microsoft y la lista de explotados, de CISA; lo nuestro es cruzarlas y mantenerlas.", "you can use, change and sell them inside your product if you link to the source. The original dates belong to Microsoft and the exploited list to CISA; our work is matching and maintaining them.")}</p>{code(f'<a href="{SITE}{PAGES["data"][lang]}/">{L(lang, "Datos de soporte de Consola Abierta", "Support data by Consola Abierta")}</a>')}
<p>{L(lang, "En un documento:", "In a document:")}</p>{code(L(lang, f"Consola Abierta (2026). Fechas de soporte de productos de Microsoft [datos]. Consultado el [fecha], en {SITE}es/datos-abiertos/", f"Consola Abierta (2026). Microsoft product support dates [data set]. Retrieved [date], from {SITE}en/open-data/"))}
<h2>{L(lang, "Una tabla para tu web o wiki", "A table for your site or wiki")}</h2><p>{L(lang, "Se actualiza sola. Cambia <code>product</code> por <code>sql-server</code>, <code>powershell</code>, <code>dotnet</code>, <code>windows</code> u <code>others</code>, y <code>lang</code> por <code>en</code> si la quieres en inglés.", "It updates itself. Change <code>product</code> to <code>sql-server</code>, <code>powershell</code>, <code>dotnet</code>, <code>windows</code> or <code>others</code>, and <code>lang</code> to <code>es</code> for Spanish.")}</p>{code(frame)}<div>{frame.replace(SITE, "/")}</div>
<h2>{L(lang, "Insignias", "Badges")}</h2><p>{L(lang, "Para un README, un informe o la ficha de un servidor. El color cambia solo: verde con soporte, ocre si queda menos de un año y rojo si ya terminó.", "For a README, a report or a server record. The colour changes by itself: green while supported, ochre with less than a year left and red once it has ended.")}</p><p>{" ".join(f'<img src="/assets/badges/support/{p["id"]}.svg" alt="{html.escape(p["name"])}" width="{badge_left(p) + 130}" height="28" loading="lazy">' for p in some)}</p>{code(f"[![Windows Server 2016]({SITE}assets/badges/support/ws2016.svg)]({SITE}{PAGES['data'][lang]}/)")}
<details><summary>{L(lang, f"Las {len(everything)} insignias", f"All {len(everything)} badges")}</summary>{k.table([L(lang, "Producto", "Product"), L(lang, "Archivo", "File")], [[html.escape(p["name"]), f'<a href="/assets/badges/support/{p["id"]}.svg">{p["id"]}.svg</a>'] for p in everything])}</details>
<h2>{L(lang, "Desde código o desde una IA", "From code or from an AI")}</h2>{code("$d = Invoke-RestMethod " + SITE + "assets/data/support-dates.json" + chr(10) + "$d.windowsServer | Select-Object name, end")}<p>{L(lang, "Se pueden leer desde cualquier web. Si los consultas a menudo, guarda una copia: cambian como mucho una vez al día. Un asistente de IA puede usar <a href=\"/es/conector-ia/\">el conector</a>.", "They can be read from any site. If you query them often, keep a copy: they change once a day at most. An AI assistant can use <a href=\"/en/ai-connector/\">the connector</a>.")}</p>
<h2>{L(lang, "Un módulo de PowerShell que los usa", "A PowerShell module that uses them")}</h2><p>{L(lang, "Dice qué correcciones le faltan a cada servidor o equipo con Windows 10 u 11 y cuáles se están explotando. Solo lee, no envía nada y funciona sin internet con una copia de los datos. Se instala desde la <a href=\"https://www.powershellgallery.com/packages/ConsolaAbierta\" target=\"_blank\" rel=\"noopener\">PowerShell Gallery</a> y el código está en <a href=\"https://github.com/raycbn/consola-abierta/tree/main/powershell\" target=\"_blank\" rel=\"noopener\">GitHub</a>, con licencia MIT, junto a los scripts de las guías.", "It says which fixes each server or Windows 10 or 11 computer lacks and which are being exploited. It only reads, sends nothing and works without internet with a copy of the data. Install it from the <a href=\"https://www.powershellgallery.com/packages/ConsolaAbierta\" target=\"_blank\" rel=\"noopener\">PowerShell Gallery</a>; the code is on <a href=\"https://github.com/raycbn/consola-abierta/tree/main/powershell\" target=\"_blank\" rel=\"noopener\">GitHub</a>, under the MIT licence, next to the scripts from the guides.")}</p>{code("Install-Module ConsolaAbierta -Scope CurrentUser" + chr(10) + "Test-CAPatchLevel" + chr(10) + "Get-CABuild -ComputerName SRV1, SRV2 | Test-CAPatchLevel")}
<h2>{L(lang, "Si ves un error", "If you see a mistake")}</h2><p>{L(lang, "Cada producto lleva el enlace a su ficha de Microsoft en el campo <code>source</code>. Si no coincide, <a href=\"/es/contacto/\">avísanos</a> y lo corregimos.", "Each product has the link to its Microsoft page in the <code>source</code> field. If it does not match, <a href=\"/en/contact/\">tell us</a> and we will fix it.")}</p>
<h2>{L(lang, "Siguiente paso", "Next step")}</h2>{cards([(f"/{PAGES['state'][lang]}/", L(lang, "Qué dicen estos datos", "What this data says"), L(lang, "Cuánto se corrige, qué se explota y con qué rapidez.", "How much is fixed, what is exploited and how fast.")), (L(lang, "/es/comprobador-versiones/", "/en/version-checker/"), L(lang, "Comprueba tu lista", "Check your list"), L(lang, "Con estos mismos datos.", "With this same data."))])}"""
    return {"title": L(lang, "Datos abiertos de soporte y parches de Microsoft", "Open data on Microsoft support and patches"), "h1": L(lang, "Fechas de soporte y parches de Microsoft, en abierto", "Microsoft support dates and patches, as open data"), "crumb": L(lang, "Datos abiertos", "Open data"), "kicker": L(lang, "JSON, CSV, tabla e insignias", "JSON, CSV, table and badges"),
            "desc": L(lang, "Fin de soporte de Windows Server, SQL Server, Exchange, PowerShell y .NET en JSON y CSV, con licencia libre, tabla para incrustar e insignias.", "End of support for Windows Server, SQL Server, Exchange, PowerShell and .NET in JSON and CSV, with an open licence, a table to embed and badges."), "deck": L(lang, "Descárgalas, incrústalas o léelas desde tu código. Gratis, citando la fuente.", "Download them, embed them or read them from your code. Free, citing the source.")}, content, day


def state_page(exposure, details, support, lang):
    day, n, today = exposure["version"], k.T[lang]["n"], dt.date.fromisoformat(exposure["version"])
    quarter = lambda d: f"{d[:4]}-{(int(d[5:7]) + 2) // 3}"
    label = lambda q: L(lang, f"{q[5]}.º trimestre de {q[:4]}", f"Q{q[5]} {q[:4]}") + (L(lang, " (en curso)", " (so far)") if q == quarter(day) else "")
    total = {i: Counter() for i in k.NAMES}
    for i, s in exposure["servers"].items():
        for r in s["releases"]:
            total[i][quarter(r[1])] += r[3]
    quarters = sorted({q for c in total.values() for q in c if q >= "2024"}, reverse=True)[:9]
    lag, listed = [], Counter()
    for c, v in exposure["cves"].items():
        dates = [next((r[1] for r in s["releases"] if r[0] == rev), None) for s in exposure["servers"].values() for x, rev in s["exploited"] if x == c]
        dates = [d for d in dates if d]
        listed[v[1][:4]] += 1
        if dates and v[1][:4] >= "2024":
            lag.append((dt.date.fromisoformat(v[1]) - dt.date.fromisoformat(min(dates))).days)
    same = sum(x <= 0 for x in lag)
    late = sorted(x for x in lag if x > 0)
    info = [v for v in details["cves"].values() if v[1] in detail.IMPACT]
    kinds, parts_, remote, critical = Counter(v[1] for v in info), Counter(v[0] for v in info), sum(v[4] for v in info), sum(v[2] == "Critical" for v in info)
    pct = lambda a, b: (f"{100 * a / b:.0f} %" if lang == "es" else f"{100 * a / b:.0f}%") if b else "—"
    everything = [p for g in GROUPS for p in support[g] if p["end"]]
    gone = sorted((p["end"], p["name"]) for p in everything if (today - dt.timedelta(days=182)).isoformat() <= p["end"] < day)
    soon = sorted((p["end"], p["name"]) for p in everything if day <= p["end"] <= (today + dt.timedelta(days=365)).isoformat())
    top = max(k.NAMES, key=lambda i: total[i][quarters[0]])
    year_ago = f"{int(quarters[0][:4]) - 1}{quarters[0][4:]}"
    growth = [L(lang, f"En el {label(quarters[0])}, Microsoft ha corregido <strong>{n(total[top][quarters[0]])} fallos</strong> en Windows Server {k.NAMES[top]}. En el mismo trimestre del año anterior fueron {n(total[top][year_ago])}.", f"In {label(quarters[0])}, Microsoft fixed <strong>{n(total[top][quarters[0]])} flaws</strong> in Windows Server {k.NAMES[top]}. In the same quarter of the year before it was {n(total[top][year_ago])}.")] if total[top][year_ago] else []
    content = f"""<h2>{L(lang, "En corto", "In short")}</h2>{ul(growth + [
        L(lang, f"Solo <strong>{n(remote)} de {n(len(info))}</strong> ({pct(remote, len(info))}) se alcanzan por red, sin cuenta y sin que nadie haga clic. Son los que mandan en un servidor expuesto.", f"Only <strong>{n(remote)} of {n(len(info))}</strong> ({pct(remote, len(info))}) are reachable over the network, without an account and without anyone clicking. They are the ones that matter on an exposed server."),
        L(lang, f"De los {len(lag)} fallos de Windows Server que CISA ha marcado como explotados desde 2024, <strong>{same} ({pct(same, len(lag))}) lo estaban ya cuando salió el parche</strong>. En el resto, la mitad tardó {n(round(statistics.median(late)))} días o menos.", f"Of the {len(lag)} Windows Server flaws that CISA has marked as exploited since 2024, <strong>{same} ({pct(same, len(lag))}) already were when the patch came out</strong>. For the rest, half took {n(round(statistics.median(late)))} days or fewer.")])}
<h2>{L(lang, "Fallos corregidos por trimestre", "Flaws fixed per quarter")}</h2>{k.table([L(lang, "Trimestre", "Quarter"), *[f"Windows Server {x}" for x in k.NAMES.values()]], [[label(q), *[n(total[i][q]) if total[i][q] else "—" for i in k.NAMES]] for q in quarters])}<p>{L(lang, "No se suman entre columnas: el mismo fallo suele estar en varias versiones. Más fallos corregidos no quiere decir que un producto sea peor: también cuenta cuánto se busca.", "Columns do not add up: the same flaw is usually in several versions. More flaws fixed does not mean a product is worse: how hard people look also counts.")}</p>
<h2>{L(lang, "Qué tipo de fallos", "What kind of flaws")}</h2><p>{L(lang, f"Los {n(len(info))} de Windows Server publicados desde julio de 2026. Microsoft considera críticos {n(critical)}.", f"The {n(len(info))} in Windows Server published since July 2026. Microsoft rates {n(critical)} as critical.")}</p>{k.table([L(lang, "Tipo", "Type"), L(lang, "Fallos", "Flaws"), "%"], [[detail.impact(t, lang), n(c), pct(c, len(info))] for t, c in kinds.most_common()])}
<h2>{L(lang, "Dónde están", "Where they are")}</h2><p>{L(lang, "Los doce componentes con más correcciones, con el nombre que les da Microsoft.", "The twelve components with the most fixes, by the name Microsoft gives them.")}</p>{k.table([L(lang, "Componente", "Component"), L(lang, "Fallos", "Flaws")], [[html.escape(a), n(c)] for a, c in parts_.most_common(12)])}
<h2>{L(lang, "Explotados, por año", "Exploited, by year")}</h2>{k.table([L(lang, "Año en que entró en la lista de CISA", "Year it entered CISA’s list"), L(lang, "Fallos de Windows Server", "Windows Server flaws")], [[y, str(c)] for y, c in sorted(listed.items(), reverse=True)])}
<h2>{L(lang, "Lo que ha perdido el soporte en seis meses", "What has lost support in six months")}</h2>{ul([f"{d}: {html.escape(x)}" for d, x in gone]) if gone else "<p>—</p>"}
<h2>{L(lang, "Lo que lo pierde en los próximos doce", "What loses it in the next twelve")}</h2>{ul([f"{d}: {html.escape(x)}" for d, x in soon]) if soon else "<p>—</p>"}
<h2>{L(lang, "Qué hacer con esto", "What to do with this")}</h2>{ul([L(lang, "<strong>No esperes a que salga en las noticias.</strong> En buena parte de los explotados, el ataque existía antes que el parche: lo que protege es instalarlo pronto, no enterarse antes.", "<strong>Do not wait for the news.</strong> For many exploited flaws the attack existed before the patch: what protects you is installing soon, not finding out sooner."), L(lang, "<strong>Ordena por exposición, no por cantidad.</strong> Cientos de correcciones entran con una sola actualización; lo que cambia es qué servidor va primero.", "<strong>Sort by exposure, not by quantity.</strong> Hundreds of fixes come in one update; what changes is which server goes first."), L(lang, "<strong>Pon fecha a lo que se queda sin soporte.</strong> Sin parches, esta tabla deja de aplicarse a ese servidor.", "<strong>Set a date for what loses support.</strong> Without patches, this table no longer applies to that server.")])}
<h2>{L(lang, "Cómo se calcula", "How it is calculated")}</h2>{ul([L(lang, "Contamos los fallos con una compilación corregida en la guía de Microsoft, en la primera que los arregla. El tipo y la puntuación se guardan desde julio de 2026.", "We count the flaws with a fixed build in Microsoft’s guide, on the first one that fixes them. Type and score are kept since July 2026."), L(lang, "El tiempo hasta la explotación es el que va del primer parche a la entrada en la lista de CISA. El ataque pudo empezar antes.", "Time to exploitation runs from the first patch to the entry on CISA’s list. The attack may have started earlier."), L(lang, f'Se recalcula cada día con <a href="/{PAGES["data"][lang]}/">datos que puedes descargar</a>. Última lectura: {k.long_date(day, lang)}. Puedes citarla con enlace.', f'Recalculated every day with <a href="/{PAGES["data"][lang]}/">data you can download</a>. Last read: {k.long_date(day, lang)}. You may cite it with a link.')])}
<h2>{L(lang, "Siguiente paso", "Next step")}</h2>{cards([(f"/{k.DST[lang]}/", L(lang, "Parches de este mes", "This month’s patches"), L(lang, "Qué instalar en cada versión.", "What to install on each version.")), (L(lang, "/es/comprobador-versiones/", "/en/version-checker/"), L(lang, "Y tus servidores", "And your servers"), L(lang, "Pega la lista y mira cuántas les faltan.", "Paste the list and see how many they lack.")), (L(lang, "/es/vigilancia/", "/en/watch/"), L(lang, "Recibe un aviso", "Get an alert"), L(lang, "Cuando se explote algo que te falta.", "When something you lack is exploited."))])}"""
    return {"title": L(lang, "Estado de los parches de Windows Server, en cifras", "The state of Windows Server patching, in figures"), "h1": L(lang, "Cuánto se corrige en Windows Server, qué se explota y con qué rapidez", "How much gets fixed in Windows Server, what is exploited and how fast"), "crumb": L(lang, "Estado de los parches", "State of patching"), "kicker": L(lang, "Informe con datos propios · Se actualiza solo", "Report with our own data · Updates itself"),
            "desc": L(lang, "Fallos corregidos por trimestre en Windows Server, de qué tipo son, cuántos se alcanzan por red y cuánto tardan en explotarse. Datos descargables.", "Flaws fixed per quarter in Windows Server, what type they are, how many are reachable over the network and how long until they are exploited. Downloadable data."), "deck": L(lang, "Cifras calculadas cada día con los datos de Microsoft y CISA.", "Figures calculated every day from Microsoft and CISA data.")}, content, day


def brand_page(lang):
    content = f"""<h2>{L(lang, "Qué es, en una frase", "What it is, in one sentence")}</h2>{code(L(lang, "Consola Abierta es una web técnica independiente para quienes administran servidores Windows: guías probadas, herramientas gratuitas y datos abiertos sobre parches y soporte, en español e inglés.", "Consola Abierta is an independent technical site for people who run Windows servers: tested guides, free tools and open data on patches and support, in Spanish and English."))}
<h2>{L(lang, "Nombre", "Name")}</h2>{ul([L(lang, "<strong>Consola Abierta</strong>, en dos palabras y con mayúsculas. No se traduce al inglés.", "<strong>Consola Abierta</strong>, two words, both capitalised. It is not translated into English. It means “open console”."), L(lang, "Viene de la consola de comandos: la abres, miras qué pasa y decides con datos.", "It comes from the command console: you open it, look at what is going on and decide with data."), L(lang, "La web es <strong>consolaabierta.com</strong>. No tenemos relación con otros proyectos del mismo nombre, como canales de vídeo.", "The site is <strong>consolaabierta.com</strong>. We are not related to other projects of the same name, such as video channels.")])}
<h2>{L(lang, "Logotipo", "Logo")}</h2><p><img src="/assets/brand.svg" width="96" height="96" alt="{L(lang, "Logotipo de Consola Abierta: una ventana de consola", "Consola Abierta logo: a console window")}"></p>{ul([f'<a href="/assets/brand.svg" download>{L(lang, "Símbolo en SVG", "Symbol as SVG")}</a>', f'<a href="/assets/logo.png" download>{L(lang, "Logotipo en PNG", "Logo as PNG")}</a>', L(lang, "Déjale aire alrededor y no le cambies el color ni la proporción.", "Leave space around it and do not change its colour or proportions.")])}
<h2>{L(lang, "Colores", "Colours")}</h2>{k.table([L(lang, "Uso", "Use"), L(lang, "Código", "Code")], [[L(lang, "Azul, enlaces y marca", "Blue, links and brand"), "<code>#24566c</code>"], [L(lang, "Tinta, texto", "Ink, text"), "<code>#1b2730</code>"], [L(lang, "Papel, fondo", "Paper, background"), "<code>#f4f5f1</code>"], [L(lang, "Teja, avisos", "Brick, warnings"), "<code>#a63a22</code>"]])}
<h2>{L(lang, "Cómo hablar de nosotros", "How to write about us")}</h2>{ul([L(lang, "Puedes citar, enlazar y usar el logotipo para referirte a la web sin pedir permiso.", "You may cite, link and use the logo to refer to the site without asking."), L(lang, "No lo uses para dar a entender que respaldamos un producto o que trabajamos contigo.", "Do not use it to suggest that we endorse a product or work with you."), L(lang, "No somos de Microsoft ni nos paga Microsoft. Windows, SQL Server y los demás nombres son marcas de sus dueños.", "We are not part of Microsoft and Microsoft does not pay us. Windows, SQL Server and the other names are trademarks of their owners.")])}
<h2>{L(lang, "Material para citar", "Material to cite")}</h2>{cards([(f"/{PAGES['state'][lang]}/", L(lang, "Estado de los parches", "State of patching"), L(lang, "Cifras propias, al día.", "Our own figures, up to date.")), (f"/{PAGES['data'][lang]}/", L(lang, "Datos abiertos", "Open data"), L(lang, "JSON, CSV e insignias.", "JSON, CSV and badges.")), (L(lang, "/es/sobre/", "/en/about/"), L(lang, "Quién la escribe", "Who writes it"), L(lang, "Y cómo se prueba lo que se publica.", "And how what is published gets tested."))])}"""
    return {"title": L(lang, "Marca y logotipo de Consola Abierta", "Consola Abierta brand and logo"), "h1": L(lang, "Consola Abierta: nombre, logotipo y cómo citarnos", "Consola Abierta: name, logo and how to cite us"), "crumb": L(lang, "Marca", "Brand"), "kicker": L(lang, "Ficha de marca", "Brand sheet"),
            "desc": L(lang, "Qué es Consola Abierta, de dónde viene el nombre, logotipo para descargar, colores y cómo citar la web.", "What Consola Abierta is, where the name comes from, logo to download, colours and how to cite the site."), "deck": L(lang, "Lo necesario para hablar de la web sin preguntarnos.", "What you need to write about the site without asking us.")}, content, "2026-12-30"


def found_page(exposure, lang):
    fixed = {q: sum(r[3] for r in exposure["servers"]["ws2025"]["releases"] if f"{q}-10" <= r[1] < f"{q}-99") for q in ("2025", "2026")}
    guide = lambda es, en, a, b: f'<a href="{L(lang, es, en)}">{L(lang, a, b)}</a>'
    n = lambda x: f"{x:,}".replace(",", L(lang, ".", ","))
    items = [
        (L(lang, "Migrar DHCP a Windows Server 2025 puede dejarte el servidor vacío", "Migrating DHCP to Windows Server 2025 can leave you with an empty server"),
         L(lang, "<code>Import-DhcpServer</code> muestra el error 20138, sobre NAP, y aun así lo importa todo. Pero si tu script para al primer error, con <code>-ErrorAction Stop</code>, se importan 0 ámbitos.", "<code>Import-DhcpServer</code> shows error 20138, about NAP, and still imports everything. But if your script stops at the first error, with <code>-ErrorAction Stop</code>, 0 scopes are imported."),
         L(lang, "Reproducido en Windows Server 2025. En 2022 no aparece.", "Reproduced on Windows Server 2025. It does not appear on 2022."), guide("/es/analisis/migrar-dhcp-windows-server-2025/", "/en/analysis/migrate-dhcp-windows-server-2025/", "Cómo migrarlo sin sustos", "How to migrate it safely"), "labs/guides-ops/lab-dhcp.ps1"),
        (L(lang, "WMIC ya no está en un Windows Server 2025 nuevo", "WMIC is already missing on a new Windows Server 2025"),
         L(lang, "Los scripts que llaman a <code>wmic</code> fallan ahí hoy, no en 2028. VBScript sigue instalado.", "Scripts that call <code>wmic</code> fail there today, not in 2028. VBScript is still installed."),
         L(lang, "Visto en las máquinas de GitHub con Windows Server 2025. Comprueba la tuya.", "Seen on GitHub’s Windows Server 2025 machines. Check yours."), guide("/es/analisis/vbscript-wmic-powershell/", "/en/analysis/vbscript-wmic-powershell/", "Equivalencias comprobadas", "Checked equivalents"), "labs/guides-ops/lab-vbs.ps1"),
        (L(lang, "Una tarea programada que falla puede decir que ha ido bien", "A scheduled task that fails can say that it went well"),
         L(lang, "Una tarea con un script de PowerShell que falla a medias puede terminar con el código 0. El programador lo da por bueno.", "A task whose PowerShell script fails halfway can finish with code 0. The scheduler takes it as a success."),
         L(lang, "Probado en Windows Server 2022 y 2025.", "Tested on Windows Server 2022 and 2025."), guide("/es/analisis/tareas-programadas-powershell-7/", "/en/analysis/scheduled-tasks-powershell-7/", "Cómo hacer que falle de verdad", "How to make it really fail"), "labs/guides-ops/lab-tasks.ps1"),
        (L(lang, "Windows Server 2025 corrige ahora muchos más fallos que hace un año", "Windows Server 2025 now fixes far more flaws than a year ago"),
         L(lang, f"{n(fixed['2026'])} fallos corregidos en el último trimestre de 2026, frente a {n(fixed['2025'])} en el mismo de 2025. No sabemos por qué: Microsoft no lo explica en sus datos.", f"{n(fixed['2026'])} flaws fixed in the last quarter of 2026, against {n(fixed['2025'])} in the same quarter of 2025. We do not know why: Microsoft’s data does not explain it."),
         L(lang, "Contado a partir de los datos públicos de Microsoft.", "Counted from Microsoft’s public data."), guide("/es/estado-parches-microsoft/", "/en/state-of-microsoft-patching/", "Todas las cifras", "All the figures"), "build-exposure.py"),
    ]
    body = "".join(f'<h2>{a}</h2><p>{b}</p><p><strong>{c}</strong> {d}. <a href="https://github.com/raycbn/consola-abierta/blob/main/{e}" rel="noopener">{L(lang, "Cómo repetirlo", "How to repeat it")}</a>.</p>' for a, b, c, d, e in items)
    content = f"""{body}<h2>{L(lang, "Usa estos datos", "Use these findings")}</h2><p>{L(lang, "Puedes citarlos y copiarlos con un enlace a esta página. ¿Te sale otro resultado? Escríbenos: si nos equivocamos, lo corregimos aquí.", "You may cite and copy them with a link to this page. Do you get a different result? Write to us: if we are wrong, we correct it here.")} <a href="{L(lang, "/es/contacto/", "/en/contact/")}">{L(lang, "Contacto", "Contact")}</a>.</p>{cards([(f"/{PAGES['data'][lang]}/", L(lang, "Datos abiertos", "Open data"), L(lang, "JSON y CSV, cada día.", "JSON and CSV, every day.")), (L(lang, "/es/laboratorios/", "/en/labs/"), L(lang, "Laboratorios", "Labs"), L(lang, "Cómo probamos lo que publicamos.", "How we test what we publish."))])}"""
    return {"title": L(lang, "Lo que hemos encontrado probando Windows Server", "What we found by testing Windows Server"), "h1": L(lang, "Lo que hemos encontrado probando Windows Server", "What we found by testing Windows Server"), "crumb": L(lang, "Hallazgos", "Findings"), "kicker": L(lang, "Hallazgos propios · Se pueden repetir", "Our own findings · You can repeat them"),
            "desc": L(lang, "Error 20138 al migrar DHCP a Windows Server 2025, WMIC que ya no está, tareas que fallan en silencio y otros hallazgos que puedes repetir.", "Error 20138 when migrating DHCP to Windows Server 2025, WMIC already gone, tasks that fail silently and other findings that you can repeat."), "deck": L(lang, "Resultados de nuestras pruebas que no vimos explicados en la documentación. Cada uno enlaza el script con el que salió.", "Results from our tests that we did not see explained in the documentation. Each one links to the script that produced it.")}, content, "2026-12-30"


def build():
    support, exposure, details = read("support-dates"), read("exposure"), read("details")
    day, everything = exposure["version"], [(g, p) for g in GROUPS for p in support[g]]
    files = {f"assets/badges/support/{p['id']}.svg": support_badge(p, day) for _, p in everything}
    files["assets/embed/support.html"] = EMBED
    files["assets/data/support-dates.csv"] = to_csv([["id", "product", "end_of_support", "build", "source"]] + [[p["id"], p["name"], p["end"] or "", p.get("build") or "", p["source"]] for _, p in everything])
    files["assets/data/windows-server-builds.csv"] = to_csv([["windows_server", "build", "date", "kb", "vulnerabilities_fixed"]] + [[k.NAMES[i], f"{s['build']}.{r[0]}", r[1], r[2], r[3]] for i in k.NAMES for s in [exposure["servers"][i]] for r in reversed(s["releases"])])
    fixed = {i: dict(map(tuple, s["exploited"])) for i, s in exposure["servers"].items()}
    files["assets/data/exploited-windows-server.csv"] = to_csv([["cve", "name", "listed_by_cisa", "ransomware", *[f"fixed_in_{x}" for x in k.NAMES.values()]]] + [[c, v[0], v[1], "yes" if v[2] else "no", *[f"{exposure['servers'][i]['build']}.{fixed[i][c]}" if c in fixed[i] else "" for i in k.NAMES]] for c, v in sorted(exposure["cves"].items(), key=lambda x: (x[1][1], x[0]), reverse=True)])
    sitemap = (ROOT / "sitemap.xml").read_text("utf-8")
    for key, make in (("data", lambda l: data_page(support, l)), ("state", lambda l: state_page(exposure, details, support, l)), ("brand", brand_page), ("found", lambda l: found_page(exposure, l))):
        for lang in ("es", "en"):
            meta, content, date = make(lang)
            files[f"{PAGES[key][lang]}/index.html"] = k.wrap(lang, PAGES[key], meta, content, date)
            url = f"{SITE}{PAGES[key][lang]}/"
            if f"<loc>{url}</loc>" not in sitemap:
                links = "".join(f'<xhtml:link rel="alternate" hreflang="{h}" href="{SITE}{PAGES[key][l]}/"/>' for h, l in (("es", "es"), ("en", "en"), ("x-default", "es")))
                sitemap = sitemap.replace("</urlset>", f" <url><loc>{url}</loc><lastmod>{date}</lastmod>{links}</url>\n</urlset>")
            sitemap = re.sub(rf"(<loc>{re.escape(url)}</loc><lastmod>)[^<]*", rf"\g<1>{date}", sitemap)
    return {**files, "sitemap.xml": sitemap}


if __name__ == "__main__":
    made = build()
    if "--check" in sys.argv[1:]:
        stale = [f for f, text in made.items() if not (ROOT / f).exists() or re.sub(r"<!--offer-->.*?<!--/offer-->", "", (ROOT / f).read_text("utf-8"), flags=re.S) != re.sub(r"<!--offer-->.*?<!--/offer-->", "", text, flags=re.S)]
        sys.exit("Outdated, run build-open-data.py: " + ", ".join(stale)) if stale else print("OPEN DATA IS CURRENT")
    else:
        for f, text in made.items():
            (ROOT / f).parent.mkdir(parents=True, exist_ok=True)
            (ROOT / f).write_text(text, "utf-8")
        print("Built", len(made), "files")
