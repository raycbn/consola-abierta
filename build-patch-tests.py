#!/usr/bin/env python3
"""Build the page and the data file with the results of the monthly update tests, from labs/patch-tuesday/results. Use --check in CI."""
import html
import importlib.util
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("patches", ROOT / "build-patches.py")
k = importlib.util.module_from_spec(spec)
sys.modules["patches"] = k
spec.loader.exec_module(k)
L = lambda lang, es, en: es if lang == "es" else en
PATHS = {"es": "es/pruebas-parches-windows-server", "en": "en/windows-server-patch-tests"}
SITE = "https://consolaabierta.com/"
VERDICT = {"ok": ("Instálalo", "Install it"), "look": ("Mira antes", "Look first"), "bad": ("Espera", "Wait")}
AREAS = {"services": ("Servicios", "Services"), "ports": ("Puertos", "Ports"), "features": ("Características", "Features"), "smb": ("SMB", "SMB"), "tls": ("TLS y cifrado", "TLS and ciphers"), "security": ("Seguridad y dominio", "Security and domain"), "audit": ("Auditoría", "Auditing"), "firewall": ("Cortafuegos", "Firewall"), "tasks": ("Tareas programadas", "Scheduled tasks")}
TESTS = {
    "Active Directory answers": "Active Directory responde", "Domain controller diagnosis (dcdiag)": "Diagnóstico del controlador (dcdiag)", "DNS resolves the domain": "El DNS resuelve el dominio", "Shared folder by name (Kerberos)": "Carpeta compartida por nombre (Kerberos)", "Shared folder by address (NTLM)": "Carpeta compartida por dirección (NTLM)",
    "LDAP with signing": "LDAP con firma", "LDAP without signing": "LDAP sin firma", "LDAP with the password in clear": "LDAP con la contraseña en claro", "LDAPS": "LDAPS", "Group Policy applies (gpupdate)": "Se aplican las directivas (gpupdate)", "A new user signs in and changes the password": "Un usuario nuevo entra y cambia la contraseña", "DHCP serves its scope": "DHCP da su ámbito",
    "Website with HTTPS": "Web con HTTPS", "Website with Windows sign-in": "Web con inicio de sesión de Windows", "TLS version agreed": "Versión de TLS acordada", "Scheduled task with its own account": "Tarea programada con cuenta propia", "PowerShell remoting": "PowerShell remoto", "Printing: queue and spooler": "Impresión: cola y servicio", "Remote Desktop service": "Servicio de Escritorio remoto",
    "VBScript": "VBScript", "Shadow copy": "Instantánea de disco (VSS)", "Defender running": "Defender en marcha", "Windows component store": "Almacén de componentes de Windows", "Automatic services running": "Servicios automáticos en marcha"}
q = lambda s: html.escape(str(s), False)
name = lambda t, lang: TESTS.get(t, t) if lang == "es" else t
num = lambda x, lang: f"{x:g}".replace(".", L(lang, ",", "."))


def summary(r, lang):
    """One or two sentences, also used in the alerts by email."""
    if r.get("failed_to_install"):
        return L(lang, "No se pudo instalar en nuestra máquina.", "It could not be installed on our machine.")
    out = []
    minutes, t = r["install"], lambda n, a, b: f"{n} {a if n == 1 else b}"
    if r["broken"]:
        out.append(L(lang, "Deja de funcionar: ", "It stops working: ") + ", ".join(name(x["test"], lang) for x in r["broken"]) + ".")
    else:
        fine = r["tests"] - len(r["already"])
        out.append(L(lang, f"Las {fine} pruebas que iban bien siguen bien.", f"The {fine} tests that passed still pass."))
    n = sum(len(v) for v in r["settings"].values()) + len(r["answers"])
    if n:
        out.append(L(lang, f"Cambia {t(n, 'ajuste o respuesta', 'ajustes o respuestas')}.", f"It changes {t(n, 'setting or answer', 'settings or answers')}."))
    if r["errors"]:
        out.append(L(lang, f"Aparece {t(len(r['errors']), 'error nuevo', 'errores nuevos')} en el registro." if len(r["errors"]) == 1 else f"Aparecen {len(r['errors'])} errores nuevos en el registro.", f"{t(len(r['errors']), 'new error', 'new errors')} in the log."))
    if r.get("attempts", 1) > 1:
        out.append(L(lang, "Falló la primera vez y se instaló a la segunda.", "It failed the first time and installed on the second attempt."))
    out.append(L(lang, f"Instalar: {num(minutes['minutes'], lang)} min, y {num(minutes['restart'], lang)} de reinicio.", f"Install: {num(minutes['minutes'], lang)} min, plus {num(minutes['restart'], lang)} to restart."))
    out.append(L(lang, "Se puede quitar.", "It can be removed.") if r["remove"] else L(lang, "No pudimos quitarlo.", "We could not remove it."))
    return " ".join(out)


def change(x, lang):
    what = f"<code>{q(x['what'][:160])}</code>"
    if x.get("gone"):
        return L(lang, f"{what} desaparece", f"{what} is gone") + (f" ({q(x['was'][:80])})" if x["was"] else "")
    if "was" in x:
        return f"{what}: <code>{q(x['was'][:80])}</code> → <code>{q(x['now'][:80])}</code>"
    return L(lang, f"{what} es nuevo", f"{what} is new") + (f": <code>{q(x['now'][:80])}</code>" if x["now"] else "")


def about(x, lang):
    """What we know about a value that shows up every month."""
    if x["what"].endswith("SecureBoot\\AvailableUpdates"):
        return L(lang, '. Lo usa Windows para <a href="/es/analisis/certificados-secure-boot-windows-server/">renovar los certificados de Secure Boot</a>', '. Windows uses it to <a href="/en/analysis/secure-boot-certificates-windows-server/">renew the Secure Boot certificates</a>')
    return ""


DOMAIN = {"MaxTicketAge", "MaxRenewAge", "MaxServiceAge", "MaxClockSkew", "TicketValidateClient", "MinimumPasswordAge", "MinimumPasswordLength", "PasswordHistorySize"}


def stayed(r, lang):
    """The values of the default domain policy go in one line: they say the same thing."""
    items = [x for v in r["stayed"].values() for x in v]
    policy = {x["what"] for x in items} >= DOMAIN
    out = [change(x, lang) + about(x, lang) for x in items if not (policy and x["what"] in DOMAIN)]
    if policy:
        out.append(L(lang, "<code>secedit</code> pasa a mostrar la directiva de contraseñas y Kerberos del dominio (mínimo de 7 caracteres, historial de 24). Son los valores normales de un dominio nuevo; antes salían a cero. Se repitió en otra máquina.", "<code>secedit</code> now shows the domain’s password and Kerberos policy (minimum of 7 characters, history of 24). Those are the normal values of a new domain; before, they showed as zero. It happened again on another machine."))
    return out


def ul(items, lang, most=12):
    items = list(items)
    more = len(items) - most
    return "<ul>" + "".join(f"<li>{x}</li>" for x in items[:most]) + (f"<li>{L(lang, f'Y {more} más, en los datos.', f'And {more} more, in the data.')}</li>" if more > 0 else "") + "</ul>"


def section(r, lang):
    head = f'<h2 id="ws{r["server"]}">Windows Server {r["server"]} · {r["kb"]}: {L(lang, *VERDICT[r["verdict"]])}</h2><p>{summary(r, lang)}</p>'
    if r.get("failed_to_install"):
        return head
    parts = []
    if r["broken"]:
        parts.append(f'<h3>{L(lang, "Lo que deja de funcionar", "What stops working")}</h3>' + ul((f"<strong>{name(x['test'], lang)}</strong>: <code>{q(x['says'][:220])}</code>" + (L(lang, " Vuelve al quitar el parche.", " It comes back when the update is removed.") if x["back"] else "") for x in r["broken"]), lang))
    if r["answers"]:
        parts.append(f'<h3>{L(lang, "Lo que responde distinto", "What answers differently")}</h3>' + ul((f"{name(x['test'], lang)}: <code>{q(x['was'][:110])}</code> → <code>{q(x['now'][:110])}</code>" for x in r["answers"]), lang))
    for area, items in r["settings"].items():
        parts.append(f"<h3>{L(lang, *AREAS[area])}</h3>" + ul((change(x, lang) for x in items), lang))
    if r["errors"]:
        parts.append(f'<h3>{L(lang, "Errores nuevos en el registro", "New errors in the log")}</h3>' + ul((f"<code>{q(x)}</code>" for x in r["errors"]), lang, 8))
    if any(r["stayed"].values()):
        parts.append(f'<h3>{L(lang, "Cambió y no volvió al quitar el parche", "It changed and did not go back when we removed the update")}</h3><p>{L(lang, "No sabemos si fue el parche o el propio Windows, así que no cuenta para el veredicto.", "We do not know whether it was the update or Windows itself, so it does not count for the verdict.")}</p>' + ul(stayed(r, lang), lang))
    if r.get("resets"):
        parts.append(f'<p>{L(lang, "Un reinicio se quedó en el logotipo de Windows y hubo que forzarlo. A estas máquinas les pasa también sin parche, así que no cuenta.", "One restart stopped at the Windows logo and we had to force it. These machines do that without an update too, so it does not count.")}</p>')
    if r["already"]:
        parts.append(f'<p>{L(lang, "Ya fallaba antes del parche, así que no cuenta: ", "It already failed before the update, so it does not count: ")}{", ".join(name(x, lang) for x in r["already"])}.</p>')
    parts.append(f'<p class="page-end">{L(lang, f"De la compilación {r["from"]} a la {r["to"]}. Descarga: {r["mb"]} MB. Cambian {r["files"]} archivos de sistema. Probado el {k.long_date(r["tested"], lang)}.", f"From build {r["from"]} to {r["to"]}. Download: {r["mb"]} MB. {r["files"]} system files change. Tested on {k.long_date(r["tested"], lang)}.")} <a href="https://github.com/raycbn/consola-abierta/blob/main/labs/patch-tuesday/results/{r["file"]}" rel="noopener">{L(lang, "Datos completos", "Full data")}</a>.</p>')
    return head + "".join(parts)


def page(latest, older, lang):
    word = lambda r: f'<strong>{L(lang, *VERDICT[r["verdict"]])}</strong>'
    row = lambda r, link=True: [f'<a href="#ws{r["server"]}">Windows Server {r["server"]}</a>' if link else f'Windows Server {r["server"]}', f'<a href="https://support.microsoft.com/help/{r["kb"][2:]}" rel="noopener">{r["kb"]}</a>', word(r), "—" if r.get("failed_to_install") else f'{r["passed"]} / {r["tests"]}', "—" if r.get("failed_to_install") else f'{num(r["install"]["minutes"], lang)} + {num(r["install"]["restart"], lang)} min', "—" if r.get("failed_to_install") else L(lang, *(("Sí", "Yes") if r["remove"] else ("No", "No")))]
    head = [L(lang, "Servidor", "Server"), L(lang, "Parche", "Update"), L(lang, "Veredicto", "Verdict"), L(lang, "Pruebas", "Tests"), L(lang, "Instalar y reiniciar", "Install and restart"), L(lang, "Se puede quitar", "Can be removed")]
    content = f"""{k.table(head, [row(r) for r in latest] + [[f"Windows Server {v}", "—", L(lang, "En curso", "Under way"), "—", "—", "—"] for v in ("2025", "2022", "2019", "2016") if v not in {r["server"] for r in latest}])}
<p>{L(lang, "Es nuestro veredicto en una máquina pequeña, no una garantía. Prueba en un servidor tuyo antes de seguir.", "This is our verdict on a small machine, not a guarantee. Test on a server of yours before you go on.")}</p>
{"".join(section(r, lang) for r in latest)}
<h2>{L(lang, "Cómo probamos", "How we test")}</h2><ol><li>{L(lang, "Arrancamos un Windows Server de evaluación y le ponemos el parche del mes anterior.", "We boot a Windows Server evaluation copy and install last month’s update.")}</li><li>{L(lang, "Montamos una empresa pequeña: dominio, DNS, DHCP, carpeta compartida, web, impresión y una tarea con su cuenta.", "We set up a small company: domain, DNS, DHCP, shared folder, website, printing and a task with its own account.")}</li><li>{L(lang, "Pasamos las pruebas y apuntamos ajustes, puertos, servicios y errores. Lo hacemos dos veces, con un reinicio en medio, para saber qué cambia solo.", "We run the tests and write down settings, ports, services and errors. We do it twice, with a restart in between, to know what changes by itself.")}</li><li>{L(lang, "Instalamos el parche nuevo, reiniciamos y repetimos.", "We install the new update, restart and repeat.")}</li><li>{L(lang, "Lo quitamos y repetimos otra vez. Así se ve qué causó el parche.", "We remove it and repeat again. That shows what the update caused.")}</li></ol>
<h2>{L(lang, "Qué significa cada veredicto", "What each verdict means")}</h2><ul><li><strong>{L(lang, *VERDICT["ok"])}:</strong> {L(lang, "todo sigue igual y se puede quitar.", "everything stays the same and it can be removed.")}</li><li><strong>{L(lang, *VERDICT["look"])}:</strong> {L(lang, "todo funciona, pero cambia algún ajuste, aparece un error o no se puede quitar. Lee qué es.", "everything works, but some setting changes, an error appears or it cannot be removed. Read what it is.")}</li><li><strong>{L(lang, *VERDICT["bad"])}:</strong> {L(lang, "no se instala o algo que funcionaba deja de funcionar. Solo lo publicamos si pasa en dos máquinas distintas.", "it does not install or something that worked stops working. We publish it only if it happens on two separate machines.")}</li></ul>
<h2>{L(lang, "Lo que no probamos", "What we do not test")}</h2><p>{L(lang, "Tus programas, tu hardware, clústeres, Hyper-V, varios controladores de dominio, SQL Server ni Exchange. Los tiempos son de una máquina virtual con 4 procesadores y 10 GB: sirven para comparar, no para planificar tu parada.", "Your programs, your hardware, clusters, Hyper-V, several domain controllers, SQL Server or Exchange. The times are from a virtual machine with 4 processors and 10 GB: they serve to compare, not to plan your downtime.")} {L(lang, "Usamos copias de evaluación de Microsoft, así que las pruebas están aseguradas hasta el 27 de junio de 2027.", "We use Microsoft evaluation copies, so the tests are secured until 27 June 2027.")} <a href="https://github.com/raycbn/consola-abierta/tree/main/labs/patch-tuesday" rel="noopener">{L(lang, "El código es público", "The code is public")}</a>.</p>
{f'<h2>{L(lang, "Meses anteriores", "Earlier months")}</h2>' + k.table([L(lang, "Mes", "Month"), *head], [[r["released"][:7], *row(r, False)] for r in older]) if older else ""}
<h2>{L(lang, "Que te llegue", "Get it by email")}</h2><div class="start-grid"><a class="start-card" href="{L(lang, "/es/vigilancia/", "/en/watch/")}"><strong>{L(lang, "Vigilancia gratuita", "Free watch")}</strong><span>{L(lang, "Un correo cuando a tu lista le falte algo.", "An email when your list lacks something.")}</span></a><!--offer--><a class="start-card" href="{L(lang, "/es/vigilancia-pro/", "/en/watch-pro/")}"><strong>{L(lang, "Vigilancia Pro · 15 € al mes", "Watch Pro · €15 a month")}</strong><span>{L(lang, "Este veredicto, solo de tus versiones, y un informe al mes.", "This verdict, only for your versions, and a report every month.")}</span></a><!--/offer--></div>"""
    meta = {"title": L(lang, "Parches de Windows Server probados: ¿instalar o esperar?", "Windows Server updates tested: install or wait?"), "h1": L(lang, "¿Instalo ya los parches de Windows Server de este mes?", "Should I install this month’s Windows Server updates yet?"), "crumb": L(lang, "Pruebas de parches", "Update tests"), "kicker": L(lang, "Instalados y quitados en cada versión · 2016 a 2025", "Installed and removed on each version · 2016 to 2025"),
            "desc": L(lang, "Instalamos los parches del mes en Windows Server 2016, 2019, 2022 y 2025 con un dominio: qué se rompe, qué cambia, cuánto tardan y si se pueden quitar.", "We install the monthly updates on Windows Server 2016, 2019, 2022 and 2025 with a domain: what breaks, what changes, how long they take and whether they can be removed."), "deck": L(lang, "Los instalamos con un dominio en marcha, repetimos las mismas pruebas antes y después, y los quitamos para saber qué causaron.", "We install them with a working domain, repeat the same tests before and after, and remove them to know what they caused.")}
    return k.wrap(lang, PATHS, meta, content, max(r["tested"] for r in latest + older))


def build():
    every = []
    for f in sorted((ROOT / "labs/patch-tuesday/results").glob("*.json")):
        every.append({**json.loads(f.read_text("utf-8")), "file": f.name})
    every.sort(key=lambda r: (r["released"], r["server"]), reverse=True)
    newest = {}
    for r in every:
        newest.setdefault(r["server"], r)
    latest = sorted(newest.values(), key=lambda r: r["server"], reverse=True)
    older = [r for r in every if r not in latest]
    data = {"version": max(r["tested"] for r in every), "about": "Verdicts of the monthly update tests of Consola Abierta. Free to use with a link.", "source": SITE + PATHS["en"] + "/",
            "results": [{"server": r["server"], "kb": r["kb"], "build": r["to"], "released": r["released"], "tested": r["tested"], "verdict": r["verdict"], "es": summary(r, "es"), "en": summary(r, "en"), **{f"url_{l}": f"/{PATHS[l]}/#ws{r['server']}" for l in PATHS}} for r in latest]}
    files = {"assets/data/patch-tests.json": json.dumps(data, ensure_ascii=False, indent=1) + "\n", **{f"{PATHS[l]}/index.html": page(latest, older, l) for l in PATHS}}
    sitemap = (ROOT / "sitemap.xml").read_text("utf-8")
    for lang in PATHS:
        url, date = f"{SITE}{PATHS[lang]}/", data["version"]
        if f"<loc>{url}</loc>" not in sitemap:
            links = "".join(f'<xhtml:link rel="alternate" hreflang="{h}" href="{SITE}{PATHS[l]}/"/>' for h, l in (("es", "es"), ("en", "en"), ("x-default", "es")))
            sitemap = sitemap.replace("</urlset>", f" <url><loc>{url}</loc><lastmod>{date}</lastmod>{links}</url>\n</urlset>")
        sitemap = re.sub(rf"(<loc>{re.escape(url)}</loc><lastmod>)[^<]*", rf"\g<1>{date}", sitemap)
    return {**files, "sitemap.xml": sitemap}


if __name__ == "__main__":
    made = build()
    plain = lambda t: re.sub(r"<!--offer-->.*?<!--/offer-->", "", t, flags=re.S)
    if "--check" in sys.argv[1:]:
        stale = [f for f, text in made.items() if not (ROOT / f).exists() or plain((ROOT / f).read_text("utf-8")) != plain(text)]
        sys.exit("Outdated, run build-patch-tests.py: " + ", ".join(stale)) if stale else print("PATCH TESTS ARE CURRENT")
    else:
        for f, text in made.items():
            (ROOT / f).parent.mkdir(parents=True, exist_ok=True)
            (ROOT / f).write_text(text, "utf-8")
        print("Built", len(made), "files")
