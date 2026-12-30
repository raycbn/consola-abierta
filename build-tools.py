#!/usr/bin/env python3
"""Build the small free tools: systeminfo reader, server comparison, patching calendar, downtime calculator and Windows Update errors.

The page skeleton comes from build-patches.py and the logic from assets/tools/quick-tools.js. Use --check in CI.
"""
import html
import importlib.util
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("patches", ROOT / "build-patches.py")
k = importlib.util.module_from_spec(spec)
spec.loader.exec_module(k)
L = lambda lang, es, en: es if lang == "es" else en
DATE = "2026-12-30"
PAGES = {"info": {"es": "es/systeminfo-parches-pendientes", "en": "en/systeminfo-missing-patches"}, "compare": {"es": "es/comparar-servidores", "en": "en/compare-servers"},
         "calendar": {"es": "es/calendario-de-parcheo", "en": "en/patching-calendar"}, "downtime": {"es": "es/calculadora-tiempo-de-parada", "en": "en/downtime-calculator"},
         "errors": {"es": "es/errores-windows-update", "en": "en/windows-update-errors"}, "review": {"es": "es/revisar-script-powershell", "en": "en/review-powershell-script"}}
DOCS = "https://learn.microsoft.com/en-us/"
FIX = {
    "store": ("Repara el almacén: <code>DISM /Online /Cleanup-Image /RestoreHealth</code>, después <code>sfc /scannow</code>, y reinicia.", "Repair the store: <code>DISM /Online /Cleanup-Image /RestoreHealth</code>, then <code>sfc /scannow</code>, and restart."),
    "cbs": ("Abre <code>C:\\Windows\\Logs\\CBS\\CBS.log</code>, busca <code>, error</code> a la hora del fallo y mira qué ruta u objeto nombra.", "Open <code>C:\\Windows\\Logs\\CBS\\CBS.log</code>, look for <code>, error</code> at the time of the failure and see which path or object it names."),
    "av": ("Mira en <code>CBS.log</code> qué archivo estaba bloqueado y revisa las exclusiones del antivirus con quien lo gestiona.", "See in <code>CBS.log</code> which file was locked and review the antivirus exclusions with whoever manages it."),
    "net": ("Comprueba el cortafuegos y el proxy hasta el origen de las actualizaciones: <code>Test-NetConnection</code> al servidor y su puerto.", "Check the firewall and the proxy up to the update source: <code>Test-NetConnection</code> to the server and its port."),
    "proxy": ("Mira el proxy del sistema, que no es el del usuario: <code>netsh winhttp show proxy</code>. El origen debe estar permitido sin autenticación.", "Look at the system proxy, which is not the user’s: <code>netsh winhttp show proxy</code>. The source must be allowed without authentication."),
    "dns": ("Resuelve el nombre desde el propio servidor con <code>Resolve-DnsName</code>, y mira <code>netsh winhttp show proxy</code>.", "Resolve the name from the server itself with <code>Resolve-DnsName</code>, and look at <code>netsh winhttp show proxy</code>."),
    "tls": ("Comprueba la hora con <code>w32tm /query /status</code> y que TLS 1.2 no esté deshabilitado en Schannel.", "Check the clock with <code>w32tm /query /status</code> and that TLS 1.2 is not disabled in Schannel."),
    "service": ("Mira el servicio con <code>Get-Service wuauserv, bits</code>. Si vuelve a quedar deshabilitado, lo cambia una directiva.", "Look at the service with <code>Get-Service wuauserv, bits</code>. If it goes back to disabled, a policy is changing it."),
    "reboot": ("Reinicia en una ventana y vuelve a buscar actualizaciones antes de tocar nada más.", "Restart in a window and look for updates again before touching anything else."),
    "again": ("Vuelve a intentarlo. Si se repite, descarga la actualización del catálogo de Microsoft e instálala a mano.", "Try again. If it happens again, download the update from the Microsoft catalogue and install it by hand."),
    "slow": ("Mira si el servidor va justo de CPU, memoria o disco durante la instalación. En una máquina virtual, dale más recursos y repite.", "See whether the server is short of CPU, memory or disk during the installation. On a virtual machine, give it more resources and repeat."),
    "spp": ("En Windows Server 2016, Microsoft lo resuelve con permisos en <code>C:\\Windows\\System32\\spp</code>. Lee su artículo antes de cambiarlos.", "On Windows Server 2016, Microsoft solves it with permissions on <code>C:\\Windows\\System32\\spp</code>. Read its article before changing them."),
    "kb": ("Compara la versión y la compilación con las del KB en el <a href=\"{lookup}\">buscador de KB</a>.", "Compare the version and build with those of the KB in the <a href=\"{lookup}\">KB lookup</a>."),
    "signin": ("Inicia sesión y repite, o instala con tu herramienta de gestión.", "Sign in and try again, or install with your management tool."),
    "policy": ("Mira a qué servidor apunta: <code>Get-ItemProperty 'HKLM:\\SOFTWARE\\Policies\\Microsoft\\Windows\\WindowsUpdate'</code>.", "See which server it points to: <code>Get-ItemProperty 'HKLM:\\SOFTWARE\\Policies\\Microsoft\\Windows\\WindowsUpdate'</code>."),
    "cache": ("Para los servicios <code>wuauserv</code>, <code>bits</code> y <code>cryptsvc</code>, renombra <code>C:\\Windows\\SoftwareDistribution</code> y <code>C:\\Windows\\System32\\catroot2</code>, y arráncalos otra vez.", "Stop the <code>wuauserv</code>, <code>bits</code> and <code>cryptsvc</code> services, rename <code>C:\\Windows\\SoftwareDistribution</code> and <code>C:\\Windows\\System32\\catroot2</code>, and start them again."),
    "wsus": ("Si pasa en muchos equipos a la vez, el problema está en WSUS: mira el grupo <code>WsusPool</code> de IIS y cuándo se hizo el último mantenimiento.", "If it happens on many machines at once, the problem is in WSUS: look at the IIS pool <code>WsusPool</code> and when maintenance was last done."),
    "log": ("Genera el registro con <code>Get-WindowsUpdateLog</code> y busca el primer error, no el último.", "Generate the log with <code>Get-WindowsUpdateLog</code> and look for the first error, not the last."),
}


def ul(items, tag="ul"):
    return f"<{tag}>" + "".join(f"<li>{x}</li>" for x in items) + f"</{tag}>"


def code(text):
    return f'<div class="article-body"><pre><code>{html.escape(text)}</code></pre></div>'


def cards(lang, keys):
    text = {"info": (L(lang, "Lee tu systeminfo", "Read your systeminfo"), L(lang, "Pégalo y mira qué parches faltan.", "Paste it and see which patches are missing.")), "compare": (L(lang, "Compara dos servidores", "Compare two servers"), L(lang, "Qué corrige uno que el otro no.", "What one fixes and the other does not.")),
            "calendar": (L(lang, "Calendario de parcheo", "Patching calendar"), L(lang, "Tus tandas en un archivo .ics.", "Your waves in an .ics file.")), "downtime": (L(lang, "Tiempo de parada", "Downtime"), L(lang, "Cuántos minutos te deja tu objetivo.", "How many minutes your target allows.")),
            "errors": (L(lang, "Errores de Windows Update", "Windows Update errors"), L(lang, "Qué significa el código y qué mirar.", "What the code means and what to look at.")), "check": (L(lang, "Comprueba todos tus servidores", "Check all your servers"), L(lang, "Pega la lista entera. Gratis.", "Paste the whole list. Free.")),
            "month": (L(lang, "Parches de este mes", "This month’s patches"), L(lang, "Qué instalar en cada versión.", "What to install on each version.")), "watch": (L(lang, "Recibe un aviso", "Get an alert"), L(lang, "Un correo cuando a tus versiones les falte algo explotado.", "An email when your versions lack something exploited."))}
    url = {**{x: f"/{v[lang]}/" for x, v in PAGES.items()}, "check": L(lang, "/es/comprobador-versiones/", "/en/version-checker/"), "month": f"/{k.DST[lang]}/", "watch": L(lang, "/es/vigilancia/", "/en/watch/")}
    return f"<h2>{L(lang, 'Siguiente paso', 'Next step')}</h2><div class=\"start-grid\">" + "".join(f'<a class="start-card" href="{url[x]}"><strong>{text[x][0]}</strong><span>{text[x][1]}</span></a>' for x in keys) + "</div>"


COMMON = """const $ = (id) => document.getElementById(id), out = $("answer"), lang = document.documentElement.lang, num = (n, d = 0) => n.toLocaleString(lang, { maximumFractionDigits: d });
const el = (t, x) => { const n = document.createElement(t); if (x !== undefined) n.textContent = x; return n; }, put = (t, o) => t.replace(/\\{(\\w+)\\}/g, (_, x) => o[x]);
const show = (...x) => { out.replaceChildren(...x); out.focus(); window.caCount?.("uso"); };
const load = (f) => fetch("/assets/data/" + f + ".json").then((r) => { if (!r.ok) throw 0; return r.json(); });
const link = (text, href) => { const a = el("a", text); a.href = href; return a; }, list = (items) => { const u = el("ul"); for (const i of items) { const li = el("li"); li.append(...[].concat(i)); u.append(li); } return u; };
"""


def script(lang, texts, body, imports):
    return f'<script type="module">\nimport {{ {imports} }} from "/assets/tools/quick-tools.js";\nconst L = {json.dumps(texts, ensure_ascii=False)};\n{COMMON}{body}\n</script>'


def private(lang):
    return f"<p>{L(lang, 'Funciona en tu navegador: lo que escribes no se envía.', 'It runs in your browser: what you type is not sent.')}</p>"


def info(lang):
    kev = L(lang, "/es/buscador-kb-cve/#", "/en/kb-cve-lookup/#")
    texts = {"fail": L(lang, "No se han podido cargar los datos. Recarga la página.", "The data could not be loaded. Reload the page."), "none": L(lang, "No reconocemos la versión. Pega la salida completa: hace falta la línea con «10.0.xxxxx» o la lista de KB. Cubrimos Windows Server 2016 a 2025 y Windows 11 con soporte.", "We do not recognise the version. Paste the full output: the line with “10.0.xxxxx” or the KB list is needed. We cover Windows Server 2016 to 2025 and supported Windows 11."),
             "nokb": L(lang, "En la lista no hay ninguna acumulativa que conozcamos. Puede llevar mucho sin parches, tener hotpatch o ser una lista cortada. Compruébalo con el número de compilación, abajo.", "There is no cumulative update we know in the list. It may have gone long without patches, use hotpatch or be a cut list. Check it with the build number, below."),
             "has": L(lang, "Última acumulativa instalada: {kb}, del {date} ({build}).", "Latest cumulative update installed: {kb}, from {date} ({build})."), "miss": L(lang, "Le faltan {n} correcciones de seguridad. De fallos explotados: {x}.", "It lacks {n} security fixes. For exploited flaws: {x}."), "ok": L(lang, "Está al día: no le falta ninguna corrección de seguridad.", "It is up to date: it lacks no security fixes."),
             "do": L(lang, "Instala {kb} ({build}). Es acumulativa: incluye las anteriores.", "Install {kb} ({build}). It is cumulative: it includes the earlier ones."), "kev": L(lang, "Fallos explotados que tiene abiertos", "Exploited flaws it has open")}
    body = """let data;
$("find").addEventListener("submit", async (e) => {
  e.preventDefault();
  try { data ||= await Promise.all([load("exposure"), load("patches")]); } catch { return show(el("p", L.fail)); }
  const r = readSystemInfo($("q").value, ...data);
  if (!r.product) return show(el("p", L.none));
  const parts = [el("h2", r.product)];
  if (!r.installed) parts.push(el("p", L.nokb));
  else { parts.push(el("p", put(L.has, r.installed)), el("p", r.missing ? put(L.miss, { n: num(r.missing), x: r.exploited.length }) : L.ok)); }
  if (!r.installed || r.missing) parts.push(el("p", put(L.do, r.latest)));
  if (r.exploited?.length) parts.push(el("h3", L.kev), list(r.exploited.slice(-12).reverse().map((c) => link(c, "KEV" + c))));
  show(...parts);
});""".replace("KEV", kev)
    sample = L(lang, "Nombre del sistema operativo: Microsoft Windows Server 2022 Standard\nVersión del sistema operativo: 10.0.20348 N/D Compilación 20348\n[…]\nRevisión(es): [01]: KB5131090", "OS Name: Microsoft Windows Server 2022 Standard\nOS Version: 10.0.20348 N/A Build 20348\n[…]\nHotfix(s): [01]: KB5131090")
    content = f"""<form id="find" class="version-check"><label for="q">{L(lang, "Pega la salida de systeminfo o de Get-HotFix", "Paste the output of systeminfo or Get-HotFix")}</label><textarea id="q" rows="9" required spellcheck="false" placeholder="{html.escape(sample)}"></textarea><div class="version-actions"><button class="action-button" type="submit">{L(lang, "Ver qué falta", "See what is missing")}</button></div></form>
{private(lang)}<div id="answer" tabindex="-1" aria-live="polite"></div>
<h2>{L(lang, "Cómo sacar la salida", "How to get the output")}</h2><p>{L(lang, "En el servidor, en una consola. Solo leen:", "On the server, in a console. Read-only:")}</p>{code("systeminfo" + chr(10) + chr(10) + "# " + L(lang, "O en PowerShell, sin el nombre del equipo:", "Or in PowerShell, without the machine name:") + chr(10) + "'10.0.' + [Environment]::OSVersion.Version.Build; (Get-HotFix).HotFixID")}
<p>{L(lang, "<code>systeminfo</code> incluye el nombre del equipo, el dominio y las direcciones IP. Aquí no se envían, pero bórralos si vas a pasar el texto a otra persona o a una IA.", "<code>systeminfo</code> includes the machine name, the domain and the IP addresses. They are not sent from here, but delete them if you are going to pass the text to someone else or to an AI.")}</p>
<h2>{L(lang, "Por qué a veces engaña", "Why it is sometimes misleading")}</h2>{ul([L(lang, "Enseña la versión (<code>20348</code>), pero no la revisión, que es la que cambia con cada parche. Por eso leemos la lista de KB.", "It shows the version (<code>20348</code>) but not the revision, which is what changes with each patch. That is why we read the KB list."), L(lang, "Un KB puede salir como instalado y faltar el reinicio.", "A KB may be listed as installed while the restart is still pending."), L(lang, "Con hotpatch, el KB es otro y puede no estar en nuestra lista.", "With hotpatch, the KB is a different one and may not be in our list."), L(lang, "La lista no incluye SQL Server, Exchange ni Office.", "The list does not include SQL Server, Exchange or Office.")])}
<p>{L(lang, "La comprobación buena es la compilación completa. Solo lee:", "The good check is the full build. Read-only:")}</p>{code(k.CHECK)}<p><a href="{L(lang, "/es/numeros-compilacion-windows/", "/en/windows-build-numbers/")}">{L(lang, "Traduce ese número aquí", "Translate that number here")}</a>.</p>{cards(lang, ["check", "month", "errors"])}
{script(lang, texts, body, "readSystemInfo")}"""
    return {"title": L(lang, "Qué parches le faltan a un servidor, con systeminfo", "Which patches a server is missing, from systeminfo"), "h1": L(lang, "Pega tu systeminfo y mira qué parches faltan", "Paste your systeminfo and see which patches are missing"), "crumb": L(lang, "Leer systeminfo", "Read systeminfo"), "kicker": L(lang, "Herramienta gratuita", "Free tool"),
            "desc": L(lang, "Pega la salida de systeminfo o Get-HotFix y mira la última acumulativa instalada, cuántas correcciones faltan y cuáles se están explotando. En tu navegador.", "Paste the output of systeminfo or Get-HotFix to see the latest cumulative update installed, how many fixes are missing and which are being exploited. In your browser."),
            "deck": L(lang, "Última acumulativa instalada, correcciones que faltan y fallos explotados abiertos.", "Latest cumulative update installed, fixes missing and exploited flaws open.")}, content


def compare(lang):
    texts = {"fail": L(lang, "No se han podido cargar los datos. Recarga la página.", "The data could not be loaded. Reload the page."), "format": L(lang, "Escribe las dos compilaciones completas, como 20348.5139 y 20348.6019.", "Enter both full builds, such as 20348.5139 and 20348.6019."), "different": L(lang, "Son versiones distintas de Windows: sus números no se pueden comparar. Compara dos servidores de la misma versión.", "They are different Windows versions: their numbers cannot be compared. Compare two servers of the same version."), "unknown": L(lang, "Solo cubrimos Windows Server 2016, 2019, 2022 y 2025.", "We only cover Windows Server 2016, 2019, 2022 and 2025."),
             "same": L(lang, "Tienen las mismas correcciones de seguridad.", "They have the same security fixes."), "a": L(lang, "El primero", "The first"), "b": L(lang, "El segundo", "The second"), "less": L(lang, "{who} va por detrás: le faltan {n} correcciones que el otro sí tiene.", "{who} is behind: it lacks {n} fixes that the other one has."), "kev": L(lang, "De ellas, de fallos explotados", "Of those, for exploited flaws"), "nokev": L(lang, "Ninguna es de un fallo explotado.", "None is for an exploited flaw."),
             "ups": L(lang, "Actualizaciones de seguridad entre los dos", "Security updates between the two"), "row": L(lang, "{date} · {kb} ({build}). Fallos: {fixes}", "{date} · {kb} ({build}). Flaws: {fixes}"), "both": L(lang, "A los dos les faltan otras {n}. La última es {kb} ({build}).", "Both lack another {n}. The latest is {kb} ({build})."), "top": L(lang, "El más avanzado está al día.", "The more advanced one is up to date.")}
    body = """let data;
$("find").addEventListener("submit", async (e) => {
  e.preventDefault();
  try { data ||= await load("exposure"); } catch { return show(el("p", L.fail)); }
  const r = compareBuilds($("a").value, $("b").value, data);
  if (r.error) return show(el("p", L[r.error]));
  const parts = [el("h2", r.product), el("p", r.behind && r.fixes ? put(L.less, { who: L[r.behind], n: num(r.fixes) }) : L.same)];
  if (r.fixes) {
    parts.push(...(r.exploited.length ? [el("h3", `${L.kev}: ${r.exploited.length}`), list(r.exploited.slice(-15).reverse().map((c) => link(c, "LOOK" + c)))] : [el("p", L.nokev)]));
    parts.push(el("h3", L.ups), list(r.updates.slice(-12).reverse().map((u) => put(L.row, { ...u, fixes: num(u.fixes) }))));
  }
  parts.push(el("p", r.bothMissing ? put(L.both, { n: num(r.bothMissing), ...r.latest }) : L.top));
  show(...parts);
});""".replace("LOOK", L(lang, "/es/buscador-kb-cve/#", "/en/kb-cve-lookup/#"))
    content = f"""<form id="find" class="version-check"><label for="a">{L(lang, "Compilación del primer servidor", "Build of the first server")}</label><input id="a" class="build-input" required autocomplete="off" placeholder="20348.5139"><br><br><label for="b">{L(lang, "Compilación del segundo", "Build of the second")}</label><input id="b" class="build-input" required autocomplete="off" placeholder="20348.6019"><div class="version-actions"><button class="action-button" type="submit">{L(lang, "Comparar", "Compare")}</button></div></form>
{private(lang)}<div id="answer" tabindex="-1" aria-live="polite"></div>
<h2>{L(lang, "Para qué sirve", "What it is for")}</h2>{ul([L(lang, "<strong>Una aplicación falla en un servidor y en otro no.</strong> Si no llevan los mismos parches, ya tienes una diferencia que mirar.", "<strong>An application fails on one server and not on another.</strong> If they do not have the same patches, you already have a difference to look at."), L(lang, "<strong>Los nodos de un clúster o los controladores de dominio.</strong> Deberían ir iguales, salvo durante la ventana.", "<strong>Cluster nodes or domain controllers.</strong> They should match, except during the window."), L(lang, "<strong>Preproducción y producción.</strong> Una prueba solo vale si las dos llevan lo mismo.", "<strong>Staging and production.</strong> A test only counts if both carry the same.")])}
<h2>{L(lang, "Sacar el número de varios a la vez", "Get the number of several at once")}</h2><p>{L(lang, "Con PowerShell remoto y permisos de administrador. Solo lee:", "With PowerShell remoting and administrator rights. Read-only:")}</p>{code("Invoke-Command -ComputerName SRV1, SRV2 {" + chr(10) + "  $v = Get-ItemProperty 'HKLM:\\SOFTWARE\\Microsoft\\Windows NT\\CurrentVersion'" + chr(10) + "  \"$($v.CurrentBuild).$($v.UBR)\"" + chr(10) + "} | Select-Object PSComputerName, @{ n = 'Build'; e = { $_ } }")}
<h2>{L(lang, "Qué no compara", "What it does not compare")}</h2><p>{L(lang, "Solo los parches de Windows, desde junio de 2021. No mira roles, controladores, .NET, directivas ni versiones de las aplicaciones. Para una lista entera con dos fechas, usa el comprobador de versiones.", "Only Windows patches, since June 2021. It does not look at roles, drivers, .NET, policies or application versions. For a whole list on two dates, use the version checker.")}</p>{cards(lang, ["check", "info", "calendar"])}
{script(lang, texts, body, "compareBuilds")}"""
    return {"title": L(lang, "Comparar los parches de dos servidores Windows", "Compare the patches of two Windows servers"), "h1": L(lang, "Qué parches tiene un servidor que el otro no", "Which patches one server has and the other lacks"), "crumb": L(lang, "Comparar servidores", "Compare servers"), "kicker": L(lang, "Herramienta gratuita", "Free tool"),
            "desc": L(lang, "Escribe la compilación de dos Windows Server y mira cuántas correcciones separan uno de otro, qué fallos explotados y qué actualizaciones.", "Enter the build of two Windows Servers and see how many fixes separate them, which exploited flaws and which updates."), "deck": L(lang, "Dos compilaciones de la misma versión, y la diferencia exacta en correcciones y fallos explotados.", "Two builds of the same version, and the exact difference in fixes and exploited flaws.")}, content


def calendar(lang):
    waves = [(L(lang, "Parches: pruebas", "Patches: test"), 2, "20:00", 2), (L(lang, "Parches: expuestos a internet", "Patches: exposed to the internet"), 3, "22:00", 3), (L(lang, "Parches: producción", "Patches: production"), 9, "22:00", 4), ("", 14, "22:00", 2)]
    months = k.MONTHS[lang]
    texts = {"month": L(lang, "Mes", "Month"), "tuesday": L(lang, "Martes de parches", "Patch Tuesday"), "frozen": L(lang, "Sin cambios", "Freeze"), "get": L(lang, "Descargar el calendario (.ics)", "Download the calendar (.ics)"), "bad": L(lang, "Pon nombre al menos a una tanda.", "Name at least one wave."), "file": L(lang, "calendario-parcheo.ics", "patching-calendar.ics"), "h2": L(lang, "Tu calendario", "Your calendar"),
             "note": L(lang, "Qué instalar en cada versión: https://consolaabierta.com/es/parches-windows-server/", "What to install on each version: https://consolaabierta.com/en/windows-server-patches/")}
    rows = "".join(f'<fieldset class="wave"><legend>{L(lang, "Tanda", "Wave")} {i + 1}</legend><p><label for="n{i}">{L(lang, "Nombre", "Name")}</label><input id="n{i}" class="build-input" value="{html.escape(n)}" maxlength="80" autocomplete="off"></p><p><label for="d{i}">{L(lang, "Días después del martes de parches", "Days after Patch Tuesday")}</label><input id="d{i}" class="build-input" type="number" min="0" max="60" value="{d}"></p><p><label for="t{i}">{L(lang, "Hora de inicio", "Start time")}</label><input id="t{i}" class="build-input" type="time" value="{t}"></p><p><label for="h{i}">{L(lang, "Duración en horas", "Duration in hours")}</label><input id="h{i}" class="build-input" type="number" min="1" max="24" value="{h}"></p></fieldset>' for i, (n, d, t, h) in enumerate(waves))
    skip = "".join(f'<label class="pick"><input type="checkbox" name="skip" value="{i + 1}"{" checked" if i == 11 else ""}> {m}</label> ' for i, m in enumerate(months))
    body = """$("plan").addEventListener("submit", (e) => {
  e.preventDefault();
  const waves = [0, 1, 2, 3].map((i) => ({ name: $("n" + i).value.trim(), days: Math.min(60, Math.max(0, +$("d" + i).value || 0)), time: $("t" + i).value || "22:00", hours: Math.min(24, Math.max(1, +$("h" + i).value || 1)) })).filter((w) => w.name);
  if (!waves.length) return show(el("p", L.bad));
  const now = new Date(), skip = [...document.querySelectorAll("[name=skip]:checked")].map((x) => +x.value);
  const plan = patchCalendar(waves, { from: `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}`, months: 12, skip, noWeekend: $("we").checked });
  const box = el("div"), table = el("table"), head = el("tr"), body = el("tbody"), day = (d) => new Date(d + "T12:00:00Z").toLocaleDateString(lang, { weekday: "short", day: "numeric", month: "short", timeZone: "UTC" });
  box.className = "table-wrap"; table.className = "data-table"; table.tabIndex = 0;
  for (const h of [L.month, L.tuesday, ...waves.map((w) => w.name)]) { const th = el("th", h); th.scope = "col"; head.append(th); }
  for (const m of plan) { const tr = el("tr"); for (const c of [m.month, day(m.tuesday), ...(m.frozen ? waves.map(() => L.frozen) : m.waves.map((w) => `${day(w.date)}, ${w.time}`))]) tr.append(el("td", c)); body.append(tr); }
  const th = el("thead"); th.append(head); table.append(th, body); box.append(table);
  const get = link(L.get, URL.createObjectURL(new Blob([toIcs(plan, L.note)], { type: "text/calendar" }))); get.download = L.file; get.className = "action-button";
  const p = el("p"); p.append(get); show(el("h2", L.h2), p, box);
});"""
    content = f"""<form id="plan" class="version-check">{rows}<p>{L(lang, "Meses sin cambios:", "Months without changes:")}</p><p>{skip}</p><p><label class="pick"><input type="checkbox" id="we" checked> {L(lang, "Si cae en fin de semana, pasarlo al lunes", "If it falls on a weekend, move it to Monday")}</label></p><div class="version-actions"><button class="action-button" type="submit">{L(lang, "Crear calendario", "Create calendar")}</button></div></form>
{private(lang)}<div id="answer" tabindex="-1" aria-live="polite"></div>
<h2>{L(lang, "Cómo repartir las tandas", "How to split the waves")}</h2>{ul([L(lang, "<strong>Pruebas, uno o dos días después.</strong> Un servidor de cada versión, con una aplicación de verdad encima.", "<strong>Test, one or two days later.</strong> One server of each version, with a real application on it."), L(lang, "<strong>Expuestos a internet, en la misma semana.</strong> Si ese mes hay un fallo explotado que les afecta, adelántalos.", "<strong>Exposed to the internet, in the same week.</strong> If that month has an exploited flaw that affects them, bring them forward."), L(lang, "<strong>Producción, la semana siguiente.</strong> Los controladores de dominio y los nodos de un clúster, de uno en uno.", "<strong>Production, the following week.</strong> Domain controllers and cluster nodes, one at a time."), L(lang, "<strong>Repesca.</strong> Los que no respondieron o no reiniciaron. Sin esta tanda, siempre se quedan los mismos.", "<strong>Catch-up.</strong> Those that did not answer or restart. Without this wave, it is always the same ones that stay behind.")])}
<h2>{L(lang, "Antes de usarlo", "Before you use it")}</h2>{ul([L(lang, "Las horas son locales: valen para el sitio donde se abra el calendario.", "Times are local: they apply wherever the calendar is opened."), L(lang, "Microsoft puede publicar una actualización fuera de su día. Este calendario no la prevé: <a href=\"/es/vigilancia/\">pide un aviso</a>.", "Microsoft may publish an update outside its day. This calendar cannot foresee it: <a href=\"/en/watch/\">ask for an alert</a>."), L(lang, "Al importarlo dos veces en Outlook o Google puede duplicar citas. Impórtalo en un calendario aparte.", "Importing it twice into Outlook or Google may duplicate events. Import it into a separate calendar.")])}{cards(lang, ["month", "downtime", "watch"])}
{script(lang, texts, body, "patchCalendar, toIcs")}"""
    return {"title": L(lang, "Calendario de parcheo de Windows Server (.ics)", "Windows Server patching calendar (.ics)"), "h1": L(lang, "Crea tu calendario de parcheo a partir del martes de parches", "Create your patching calendar from Patch Tuesday"), "crumb": L(lang, "Calendario de parcheo", "Patching calendar"), "kicker": L(lang, "Herramienta gratuita", "Free tool"),
            "desc": L(lang, "Di cuántos días después del martes de parches va cada tanda y descarga doce meses de ventanas en un .ics para Outlook, Google o Apple.", "Say how many days after Patch Tuesday each wave goes and download twelve months of windows in an .ics for Outlook, Google or Apple."), "deck": L(lang, "Doce meses de ventanas, con tus tandas, tus horas y tus meses sin cambios.", "Twelve months of windows, with your waves, your times and your freeze months.")}, content


def downtime(lang):
    texts = {"bad": L(lang, "El objetivo debe estar entre 0 y 100.", "The target must be between 0 and 100."), "h2": L(lang, "Tu objetivo, en tiempo", "Your target, in time"), "day": L(lang, "Al día", "Per day"), "week": L(lang, "A la semana", "Per week"), "month": L(lang, "Al mes", "Per month"), "year": L(lang, "Al año", "Per year"), "min": "min", "h": "h", "s": "s",
             "ok": L(lang, "Los reinicios previstos gastan {p} al año. Te quedan {l} para lo que no está previsto.", "Planned restarts use {p} a year. You have {l} left for the unplanned."), "ko": L(lang, "Los reinicios previstos gastan {p} al año: ya superan el objetivo en {l}, sin contar averías. Hace falta más de un servidor, o pactar que la ventana no cuenta.", "Planned restarts use {p} a year: they already exceed the target by {l}, without counting failures. You need more than one server, or an agreement that the window does not count."),
             "chain": L(lang, "La cadena de dependencias da un {x} %: hasta {m} de parada al año.", "The chain of dependencies gives {x}%: up to {m} of downtime a year."), "cok": L(lang, "Cumple el objetivo.", "It meets the target."), "cko": L(lang, "No llega al objetivo aunque tu servidor no falle nunca.", "It misses the target even if your server never fails."), "cost": L(lang, "Agotar ese margen costaría {c} al año.", "Using up that margin would cost {c} a year.")}
    body = """const time = (m) => (m >= 120 ? `${num(m / 60, 1)} ${L.h}` : m >= 1 ? `${num(m, 1)} ${L.min}` : `${num(m * 60, 0)} ${L.s}`), value = (id) => +String($(id).value).replace(",", ".") || 0;
$("calc").addEventListener("submit", (e) => {
  e.preventDefault();
  const chain = $("c").value.split(/[\\s;]+|,\\s+/).map((x) => +x.replace(",", ".").replace("%", "")).filter((x) => x > 0 && x <= 100);
  const r = downtime({ target: value("g"), restarts: value("r"), minutes: value("m"), chain, cost: value("e") });
  if (!r) return show(el("p", L.bad));
  const parts = [el("h2", L.h2), list(["day", "week", "month", "year"].map((x) => `${L[x]}: ${time(r[x])}`))];
  if (r.planned) parts.push(el("p", put(r.left >= 0 ? L.ok : L.ko, { p: time(r.planned), l: time(Math.abs(r.left)) })));
  if (r.chain) parts.push(el("p", put(L.chain, { x: num(r.chain.percent, 3), m: time(r.chain.minutes) }) + " " + (r.chain.meets ? L.cok : L.cko)));
  if (r.cost) parts.push(el("p", put(L.cost, { c: new Intl.NumberFormat(lang, { style: "currency", currency: "EUR", maximumFractionDigits: 0 }).format(r.cost) })));
  show(...parts);
});"""
    f = lambda i, label, v, extra="": f'<p><label for="{i}">{label}</label><input id="{i}" class="build-input" inputmode="decimal" value="{v}" autocomplete="off"{extra}></p>'
    nines = [["99 %", "3,65 días", "7,3 h"], ["99,5 %", "1,83 días", "3,65 h"], ["99,9 %", "8,76 h", "43,8 min"], ["99,95 %", "4,38 h", "21,9 min"], ["99,99 %", "52,6 min", "4,4 min"]]
    if lang == "en":
        nines = [[c.replace(",", ".").replace(" %", "%").replace("días", "days") for c in r] for r in nines]
    content = f"""<form id="calc" class="version-check">{f("g", L(lang, "Objetivo de disponibilidad (%)", "Availability target (%)"), L(lang, "99,9", "99.9"), " required")}{f("r", L(lang, "Reinicios previstos al mes", "Planned restarts per month"), "1")}{f("m", L(lang, "Minutos de parada en cada uno", "Minutes down in each"), "15")}{f("c", L(lang, "Disponibilidad de lo que necesita para funcionar, separada por espacios", "Availability of what it needs to work, separated by spaces"), L(lang, "99,95 99,9", "99.95 99.9"))}{f("e", L(lang, "Coste de una hora parado, en euros (opcional)", "Cost of one hour down, in euros (optional)"), "")}<div class="version-actions"><button class="action-button" type="submit">{L(lang, "Calcular", "Calculate")}</button></div></form>
{private(lang)}<div id="answer" tabindex="-1" aria-live="polite"></div>
<h2>{L(lang, "Los nueves, en tiempo", "The nines, in time")}</h2>{k.table([L(lang, "Objetivo", "Target"), L(lang, "Parada al año", "Downtime per year"), L(lang, "Parada al mes", "Downtime per month")], nines)}
<h2>{L(lang, "Lo que casi nadie suma", "What almost nobody adds up")}</h2>{ul([L(lang, "<strong>Los parches.</strong> Un reinicio de 15 minutos al mes son 3 horas al año. Con un solo servidor y un 99,99 %, ya no cumples.", "<strong>Patches.</strong> A 15-minute restart each month is 3 hours a year. With a single server and 99.99%, you already miss it."), L(lang, "<strong>Las dependencias.</strong> Si tu aplicación necesita un directorio al 99,9 % y una base de datos al 99,9 %, el conjunto queda en un 99,8 %.", "<strong>Dependencies.</strong> If your application needs a directory at 99.9% and a database at 99.9%, the whole is at 99.8%."), L(lang, "<strong>Qué cuenta como parada.</strong> Decide por escrito si la ventana de mantenimiento cuenta y desde dónde se mide.", "<strong>What counts as downtime.</strong> Decide in writing whether the maintenance window counts and where it is measured from.")])}
<h2>{L(lang, "Cómo se calcula", "How it is calculated")}</h2><p>{L(lang, "Un año de 365 días. Las dependencias se multiplican, lo que supone que fallan por separado: si comparten red, electricidad o proveedor, la realidad es peor. No es un compromiso de servicio ni sustituye a medir.", "A 365-day year. Dependencies are multiplied, which assumes they fail separately: if they share network, power or provider, reality is worse. It is not a service commitment and does not replace measuring.")}</p>{cards(lang, ["calendar", "compare", "month"])}
{script(lang, texts, body, "downtime")}"""
    return {"title": L(lang, "Calculadora de tiempo de parada y disponibilidad", "Downtime and availability calculator"), "h1": L(lang, "Cuánta parada te permite tu objetivo de disponibilidad", "How much downtime your availability target allows"), "crumb": L(lang, "Tiempo de parada", "Downtime"), "kicker": L(lang, "Calculadora gratuita", "Free calculator"),
            "desc": L(lang, "Pasa un 99,9 % a minutos, resta los reinicios de los parches y multiplica las dependencias. Mira si tu objetivo se puede cumplir.", "Turn 99.9% into minutes, subtract patching restarts and multiply the dependencies. See whether your target can be met."), "deck": L(lang, "En minutos, restando los reinicios de los parches y contando de qué depende.", "In minutes, minus patching restarts and counting what it depends on.")}, content


def errors(lang):
    data = json.loads((ROOT / "content/tools-errors.json").read_text("utf-8"))
    lookup = L(lang, "/es/buscador-kb-cve/", "/en/kb-cve-lookup/")
    fix = lambda key: FIX[key][lang == "en"].replace("{lookup}", lookup)
    rows = "".join(f'<tr id="{c}"><td><code>{c}</code><br><small>{n}</small></td><td>{L(lang, es, en)}</td><td>{fix(f)}</td></tr>' for c, n, es, en, f in sorted(data))
    texts = {"bad": L(lang, "Escribe un código como 0x80244022 o -2145107934.", "Enter a code such as 0x80244022 or -2145107934."), "none": L(lang, "{c} no está en nuestra tabla. Búscalo en la referencia de Microsoft, abajo.", "{c} is not in our table. Look it up in Microsoft’s reference, below."), "do": L(lang, "Qué mirar", "What to look at")}
    body = """$("find").addEventListener("submit", (e) => { e.preventDefault(); run($("q").value); });
function run(q) {
  const c = normalCode(q); if (!c) return show(el("p", L.bad));
  const row = document.getElementById(c); if (!row) return show(el("p", put(L.none, { c })));
  const [name, means, fix] = row.cells, p = el("p"); p.append(...[...fix.childNodes].map((n) => n.cloneNode(true)));
  show(el("h2", c), el("p", means.textContent), el("h3", L.do), p);
}
const from = normalCode(location.hash.slice(1)); if (from) { $("q").value = from; run(from); }"""
    content = f"""<form id="find" class="version-check"><label for="q">{L(lang, "Código de error", "Error code")}</label><input id="q" class="build-input" required autocomplete="off" placeholder="0x80244022"><div class="version-actions"><button class="action-button" type="submit">{L(lang, "Buscar", "Search")}</button></div></form>
{private(lang)}<div id="answer" tabindex="-1" aria-live="polite"></div>
<h2>{L(lang, "Antes de probar nada", "Before you try anything")}</h2>{ul([L(lang, "<strong>¿Le pasa a uno o a muchos?</strong> Si es a muchos a la vez, no toques los equipos: mira WSUS, el proxy o el cortafuegos.", "<strong>Is it one machine or many?</strong> If it is many at once, leave the machines alone: look at WSUS, the proxy or the firewall."), L(lang, "<strong>Busca el primer error, no el último.</strong> El que enseña la ventana suele ser la consecuencia.", "<strong>Look for the first error, not the last.</strong> The one the window shows is usually the consequence."), L(lang, "<strong>Mira el espacio en disco y si hay un reinicio pendiente.</strong> Es rápido y resuelve muchos casos.", "<strong>Check disk space and whether a restart is pending.</strong> It is quick and solves many cases.")])}
<p>{L(lang, "Los últimos fallos de instalación con su código. Solo lee:", "The latest installation failures with their code. Read-only:")}</p>{code("Get-WinEvent -FilterHashtable @{ LogName = 'System'; ProviderName = 'Microsoft-Windows-WindowsUpdateClient'; Id = 20 } -MaxEvents 10 -ErrorAction SilentlyContinue |" + chr(10) + "  Select-Object TimeCreated, Message | Format-List")}
<h2>{L(lang, "Los códigos más habituales", "The most common codes")}</h2><div class="table-wrap"><table class="data-table" tabindex="0"><thead><tr><th scope="col">{L(lang, "Código", "Code")}</th><th scope="col">{L(lang, "Qué significa", "What it means")}</th><th scope="col">{L(lang, "Qué mirar primero", "What to look at first")}</th></tr></thead><tbody>{rows}</tbody></table></div>
<h2>{L(lang, "De dónde sale y qué no cubre", "Where this comes from and what it does not cover")}</h2><p>{L(lang, "El significado sale de dos páginas de Microsoft: ", "The meanings come from two Microsoft pages: ")}<a href="{DOCS}windows/deployment/update/windows-update-error-reference" target="_blank" rel="noopener">{L(lang, "la referencia de códigos", "the code reference")}</a> {L(lang, "y", "and")} <a href="{DOCS}troubleshoot/windows-client/installing-updates-features-roles/common-windows-update-errors" target="_blank" rel="noopener">{L(lang, "los errores habituales", "the common errors")}</a>. {L(lang, "«Qué mirar primero» es nuestro criterio a partir de ellas. No hemos provocado cada error: prueba en un equipo antes de repetirlo en muchos.", "“What to look at first” is our own reading of them. We have not reproduced each error: try it on one machine before repeating it on many.")}</p>{cards(lang, ["info", "month", "check"])}
{script(lang, texts, body, "normalCode")}"""
    return {"title": L(lang, "Códigos de error de Windows Update y qué mirar", "Windows Update error codes and what to look at"), "h1": L(lang, "Qué significa ese error de Windows Update y qué mirar primero", "What that Windows Update error means and what to look at first"), "crumb": L(lang, "Errores de Windows Update", "Windows Update errors"), "kicker": L(lang, "Referencia gratuita", "Free reference"),
            "desc": L(lang, f"{len(data)} códigos de error de Windows Update y WSUS explicados en una frase, como 0x80244022 o 0x800f0922, con lo primero que hay que mirar.", f"{len(data)} Windows Update and WSUS error codes explained in one sentence, such as 0x80244022 or 0x800f0922, with the first thing to look at."), "deck": L(lang, "El código, en una frase, y la comprobación que ahorra más tiempo.", "The code in one sentence, and the check that saves the most time.")}, content


def review(lang):
    texts = {"broken": L(lang, "Fallará o dejará de funcionar", "Will fail or stop working"), "risk": L(lang, "Peligroso", "Dangerous"), "change": L(lang, "Cambia algo en el servidor", "Changes something on the server"), "check": L(lang, "Puede esconder un fallo", "May hide a failure"), "line": L(lang, "Línea", "Line"), "lines": L(lang, "Líneas", "Lines"), "src": L(lang, "Fuente", "Source"), "guide": L(lang, "Guía", "Guide"),
             "none": L(lang, "No hemos encontrado nada de nuestra lista. No significa que sea seguro: léelo antes de ejecutarlo.", "We found nothing from our list. It does not mean it is safe: read it before you run it."), "ro": L(lang, "No vemos órdenes que cambien el servidor.", "We see no commands that change the server."), "rw": L(lang, "Contiene órdenes que cambian el servidor.", "It contains commands that change the server."), "h": L(lang, "Resultado", "Result")}
    body = """$("find").addEventListener("submit", (e) => {
  e.preventDefault();
  const r = reviewScript($("q").value, lang), parts = [el("h2", L.h), el("p", r.readOnly ? L.ro : L.rw)];
  if (!r.findings.length) parts.push(el("p", L.none));
  for (const kind of ["broken", "risk", "change", "check"]) {
    const found = r.findings.filter((f) => f.kind === kind); if (!found.length) continue;
    parts.push(el("h3", L[kind]), list(found.map((f) => [el("strong", `${f.count > 1 ? L.lines : L.line} ${f.lines.slice(0, 8).join(", ")}${f.count > 8 ? "…" : ""}`), ". " + f.text, ...(f.source ? [" ", link(L.src, f.source)] : []), ...(f.guide ? [" · ", link(L.guide, f.guide)] : [])])));
  }
  show(...parts);
});"""
    content = f"""<form id="find" class="version-check"><label for="q">{L(lang, "Pega el script (PowerShell, .cmd o .vbs)", "Paste the script (PowerShell, .cmd or .vbs)")}</label><textarea id="q" rows="14" required spellcheck="false" placeholder="wmic os get caption&#10;Get-Service | Where-Object Status -eq Running"></textarea><div class="version-actions"><button class="action-button" type="submit">{L(lang, "Revisar", "Review")}</button></div></form>
{private(lang)}<div id="answer" tabindex="-1" aria-live="polite"></div>
<h2>{L(lang, "Qué busca", "What it looks for")}</h2>{ul([L(lang, "<strong>Lo retirado:</strong> WMIC, VBScript, <code>Get-WmiObject</code>, <code>Get-EventLog</code>, los módulos MSOnline y AzureAD, EWS. Una IA los sigue proponiendo porque aprendió de scripts antiguos.", "<strong>What is retired:</strong> WMIC, VBScript, <code>Get-WmiObject</code>, <code>Get-EventLog</code>, the MSOnline and AzureAD modules, EWS. An AI keeps suggesting them because it learned from old scripts."), L(lang, "<strong>Lo peligroso:</strong> descargar y ejecutar sin leer, contraseñas escritas, certificados sin comprobar, protecciones apagadas.", "<strong>What is dangerous:</strong> downloading and running unread, written passwords, unchecked certificates, protections turned off."), L(lang, "<strong>Lo que cambia el servidor:</strong> para saber si de verdad «solo lee».", "<strong>What changes the server:</strong> to know whether it really “only reads”."), L(lang, "<strong>Lo que calla:</strong> errores silenciados que hacen que un fallo parezca un éxito.", "<strong>What stays quiet:</strong> silenced errors that make a failure look like a success.")])}
<h2>{L(lang, "Lo que no puede hacer", "What it cannot do")}</h2><p>{L(lang, "Busca texto, línea a línea. No ejecuta el script, no entiende lo que pretende y no ve una orden montada por partes. Que no salga nada no es un visto bueno. Para un repaso más completo, usa también <a href=\"https://learn.microsoft.com/en-us/powershell/utility-modules/psscriptanalyzer/overview\" target=\"_blank\" rel=\"noopener\">PSScriptAnalyzer</a>, de Microsoft, y pruébalo en una máquina que puedas perder.", "It searches text, line by line. It does not run the script, does not understand what it is for and does not see a command built in pieces. An empty result is not an approval. For a fuller check, also use Microsoft’s <a href=\"https://learn.microsoft.com/en-us/powershell/utility-modules/psscriptanalyzer/overview\" target=\"_blank\" rel=\"noopener\">PSScriptAnalyzer</a>, and try it on a machine you can afford to lose.")}</p>{code("Install-Module PSScriptAnalyzer -Scope CurrentUser" + chr(10) + "Invoke-ScriptAnalyzer -Path .\\script.ps1")}
<p>{L(lang, "¿Lo escribe tu asistente? <a href=\"/es/conector-ia/\">El conector</a> le deja pasar esta misma revisión antes de dártelo.", "Does your assistant write it? <a href=\"/en/ai-connector/\">The connector</a> lets it run this same review before giving it to you.")}</p>{cards(lang, ["errors", "check", "month"])}
{script(lang, texts, body, "reviewScript").replace("quick-tools.js", "review-script.js")}"""
    return {"title": L(lang, "Revisar un script de PowerShell antes de ejecutarlo", "Review a PowerShell script before you run it"), "h1": L(lang, "Revisa ese script antes de ejecutarlo en un servidor", "Review that script before you run it on a server"), "crumb": L(lang, "Revisar un script", "Review a script"), "kicker": L(lang, "Herramienta gratuita", "Free tool"),
            "desc": L(lang, "Pega un script tuyo o de una IA y mira qué órdenes están retiradas, cuáles son peligrosas, qué cambia y qué errores calla. En tu navegador.", "Paste a script, yours or from an AI, and see which commands are retired, which are dangerous, what it changes and which errors it hides. In your browser."), "deck": L(lang, "Órdenes retiradas, riesgos y cambios, con su línea y lo que hay que usar en su lugar.", "Retired commands, risks and changes, with their line and what to use instead.")}, content


def build():
    files, sitemap = {}, (ROOT / "sitemap.xml").read_text("utf-8")
    for key, make in {"info": info, "compare": compare, "calendar": calendar, "downtime": downtime, "errors": errors, "review": review}.items():
        for lang in ("es", "en"):
            meta, content = make(lang)
            files[f"{PAGES[key][lang]}/index.html"] = k.wrap(lang, PAGES[key], meta, content, DATE)
            url = f"https://consolaabierta.com/{PAGES[key][lang]}/"
            if f"<loc>{url}</loc>" not in sitemap:
                links = "".join(f'<xhtml:link rel="alternate" hreflang="{h}" href="https://consolaabierta.com/{PAGES[key][l]}/"/>' for h, l in (("es", "es"), ("en", "en"), ("x-default", "es")))
                sitemap = sitemap.replace("</urlset>", f" <url><loc>{url}</loc><lastmod>{DATE}</lastmod>{links}</url>\n</urlset>")
    return {**files, "sitemap.xml": sitemap}


# build-offers.py adds its block afterwards, so it does not count as a difference.
plain = lambda text: re.sub(r"<!--offer-->.*?<!--/offer-->", "", text, flags=re.S)

if __name__ == "__main__":
    made = build()
    if "--check" in sys.argv[1:]:
        stale = [f for f, text in made.items() if not (ROOT / f).exists() or plain((ROOT / f).read_text("utf-8")) != plain(text)]
        sys.exit("Outdated, run build-tools.py: " + ", ".join(stale)) if stale else print("TOOL PAGES ARE CURRENT")
    else:
        for f, text in made.items():
            (ROOT / f).parent.mkdir(parents=True, exist_ok=True)
            (ROOT / f).write_text(text, "utf-8")
        print("Built", len(made), "files")
