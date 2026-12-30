"""One page per recent Windows Server update and per exploited flaw, plus the table of build numbers.

Loaded by build-patches.py, which provides "kit". Only updates and flaws with details of our own get a page.
"""
import datetime as dt
import html
import json
from collections import Counter

k = kit  # noqa: F821 - set by build-patches.py
L = lambda lang, es, en: es if lang == "es" else en
KB_SINCE, CVE_SINCE = "2026-10", "2026-07"
BUILDS = {"es": "es/numeros-compilacion-windows", "en": "en/windows-build-numbers"}
LOOKUP = {"es": "es/buscador-kb-cve", "en": "en/kb-cve-lookup"}
VERSION = {i: {"es": f"es/versiones/windows-server-{n}", "en": f"en/lifecycle/windows-server-{n}"} for i, n in k.NAMES.items()}
CVE = "https://msrc.microsoft.com/update-guide/vulnerability/"
kb_route = lambda kb: {"es": f"es/kb/{kb.lower()}", "en": f"en/kb/{kb.lower()}"}
cve_route = lambda cve: {"es": f"es/cve/{cve.lower()}", "en": f"en/cve/{cve.lower()}"}
IMPACT = {"Remote Code Execution": "Ejecución remota de código", "Elevation of Privilege": "Elevación de privilegios", "Information Disclosure": "Filtración de información", "Denial of Service": "Denegación de servicio",
          "Security Feature Bypass": "Salto de una protección", "Tampering": "Manipulación", "Spoofing": "Suplantación"}
MEANS = {
    "Remote Code Execution": ("Alguien puede ejecutar su propio código en el servidor desde fuera de él.", "Someone can run their own code on the server from outside it."),
    "Elevation of Privilege": ("Quien ya ha entrado, aunque sea con una cuenta normal, puede hacerse con más permisos. Es el segundo paso de muchos ataques.", "Someone already inside, even with an ordinary account, can gain more rights. It is the second step of many attacks."),
    "Information Disclosure": ("Permite leer datos que no deberían verse, como trozos de memoria.", "It allows data that should not be visible, such as pieces of memory, to be read."),
    "Security Feature Bypass": ("Permite saltarse una protección que debería frenar otro ataque.", "It allows a protection that should stop another attack to be bypassed."),
    "Denial of Service": ("Permite dejar el servicio sin responder.", "It allows the service to be left unresponsive."),
    "Tampering": ("Permite cambiar datos sin permiso.", "It allows data to be changed without permission."), "Spoofing": ("Permite hacerse pasar por otro.", "It allows someone to pose as another."),
}
# What to try after installing, by the component Microsoft names. (words to look for, Spanish, English)
TESTS = [
    (("Kerberos", "Active Directory Domain", "LSASS", "Netlogon", "NTLM"), "Inicio de sesión: entra con una cuenta de dominio y comprueba la replicación con <code>repadmin /replsummary</code>.", "Sign-in: sign in with a domain account and check replication with <code>repadmin /replsummary</code>."),
    (("Print",), "Impresión: imprime una página desde un equipo y desde el servidor de impresión.", "Printing: print a page from a workstation and from the print server."),
    (("SMB", "Distributed File System", "Offline Files"), "Archivos compartidos: abre, guarda y renombra un archivo en un recurso compartido.", "File shares: open, save and rename a file on a share."),
    (("Internet Information", "HTTP.sys"), "Webs en IIS: abre cada sitio y mira si hay errores 5xx en el registro.", "IIS sites: open each site and look for 5xx errors in the log."),
    (("Remote Desktop Services", "Remote Desktop Gateway", "Remote Desktop Licensing"), "Escritorio remoto: abre una sesión nueva, y otra a través de la puerta de enlace si la usas.", "Remote Desktop: open a new session, and another through the gateway if you use one."),
    (("Remote Access", "RRAS", "SSTP", "Tunneling", "IKE"), "VPN: conecta un equipo desde fuera de la red.", "VPN: connect a device from outside the network."),
    (("DNS",), "DNS: resuelve un nombre interno y otro externo con <code>Resolve-DnsName</code>.", "DNS: resolve one internal and one external name with <code>Resolve-DnsName</code>."),
    (("DHCP Server",), "DHCP: renueva la dirección de un equipo y comprueba que recibe la suya.", "DHCP: renew the address of a device and check that it gets one."),
    (("Hyper-V",), "Hyper-V: arranca una máquina virtual y, si hay clúster, muévela de nodo.", "Hyper-V: start a virtual machine and, in a cluster, move it to another node."),
    (("Failover Cluster",), "Clúster: mueve un rol a otro nodo y devuélvelo.", "Cluster: move a role to another node and back."),
    (("Storage", "ReFS", "iSCSI", "NTFS", "BitLocker"), "Almacenamiento: mira que todos los volúmenes estén montados y correctos con <code>Get-Volume</code>.", "Storage: check that every volume is mounted and healthy with <code>Get-Volume</code>."),
    (("Federation Services",), "AD FS: inicia sesión en una aplicación federada.", "AD FS: sign in to a federated application."),
    (("Message Queuing",), "MSMQ: comprueba que las colas avanzan.", "MSMQ: check that the queues are moving."),
    (("Certificate",), "Certificados: pide uno de prueba a tu autoridad de certificación.", "Certificates: request a test one from your certification authority."),
    (("PowerShell", "Management Instrumentation"), "Automatización: lanza a mano una tarea programada que use PowerShell o WMI.", "Automation: run by hand a scheduled task that uses PowerShell or WMI."),
]


def ul(items, tag="ul"):
    return f"<{tag}>" + "".join(f"<li>{x}</li>" for x in items) + f"</{tag}>"


def code(text):
    return f'<div class="article-body"><pre><code>{html.escape(text)}</code></pre></div>'


def cards(items):
    return '<div class="start-grid">' + "".join(f'<a class="start-card" href="{u}"><strong>{a}</strong><span>{b}</span></a>' for u, a, b in items) + "</div>"


def impact(name, lang):
    return IMPACT.get(name, name) if lang == "es" else name


def number(value, lang):
    return str(value).replace(".", ",") if lang == "es" else str(value)


def strip_ads(page):
    """These pages come from data, so they carry no ad code."""
    import re
    return re.sub(r'<script async src="https://pagead2[^>]*></script>\n?', "", page)


def updates(data):
    """kb -> [(server, release, index)] for security updates that get a page."""
    out = {}
    for ident in k.NAMES:
        s = data["servers"][ident]
        for r in s["releases"]:
            if r[3] and r[1] >= KB_SINCE and r[2]:
                out.setdefault(r[2], []).append((ident, r))
    return out


def exploited(data, details):
    return [c for c, v in sorted(data["cves"].items(), key=lambda x: (x[1][1], x[0]), reverse=True) if v[1] >= CVE_SINCE and details["cves"].get(c, [0, ""])[1] in IMPACT]


def kb_page(data, fixes, details, kb, where, lang):
    n, day = k.T[lang]["n"], data["version"]
    ident, rel = where[0]
    s, name = data["servers"][ident], "Windows Server " + k.NAMES[ident]
    rev, date, _, count = rel
    build, col = f"{s['build']}.{rev}", fixes["servers"].index(ident)
    secure = [r for r in s["releases"] if r[3]]
    last = secure[-1]
    before = [r for r in secure if r[0] < rev][-1]
    mine = [c for c, v in fixes["cves"].items() if v[col] == rev]
    info = {c: details["cves"][c] for c in mine if c in details["cves"] and details["cves"][c][1] in IMPACT}
    hits = [c for c, r in s["exploited"] if r == rev]
    critical, remote = sum(v[2] == "Critical" for v in info.values()), sorted((c for c, v in info.items() if v[4]), key=lambda c: (-info[c][3], c))
    newer = sum(r[3] for r in secure if r[0] > rev)
    facts = [L(lang, f"Es la actualización de <strong>{name}</strong> del {k.long_date(date, lang)}. Deja el servidor en la compilación <strong><code>{build}</code></strong>.", f"It is the <strong>{name}</strong> update of {k.long_date(date, lang)}. It takes the server to build <strong><code>{build}</code></strong>."),
             (L(lang, "Corrige <strong>1 fallo</strong>", "It fixes <strong>1 flaw</strong>") if count == 1 else L(lang, f"Corrige <strong>{n(count)} fallos</strong>", f"It fixes <strong>{n(count)} flaws</strong>")) + (L(lang, f", {critical} de ellos críticos según Microsoft", f", {critical} of them critical according to Microsoft") if critical and count > 1 else "") + ".",
             (L(lang, f"<strong>{len(hits)}</strong> " + ("está" if len(hits) == 1 else "están") + " en la lista de fallos explotados de CISA: no esperes a la próxima ventana en los servidores expuestos.", f"<strong>{len(hits)}</strong> " + ("is" if len(hits) == 1 else "are") + " on CISA’s list of exploited flaws: do not wait for the next window on exposed servers.") if hits else L(lang, "Ninguno está por ahora en la lista de fallos explotados de CISA.", "None is on CISA’s list of exploited flaws so far.")),
             L(lang, "Hay que reiniciar. Es acumulativa: incluye las anteriores.", "It needs a restart. It is cumulative: it includes the earlier ones."),
             (L(lang, "Es la última actualización de seguridad de esta versión.", "It is the latest security update for this version.") if last[0] == rev else L(lang, f"<strong>Hay una más nueva: {k.link(last[2])}</strong> (<code>{s['build']}.{last[0]}</code>), que corrige {n(newer)} {'fallo' if newer == 1 else 'fallos'} más. Instala esa.", f"<strong>There is a newer one: {k.link(last[2])}</strong> (<code>{s['build']}.{last[0]}</code>), which fixes {n(newer)} more {'flaw' if newer == 1 else 'flaws'}. Install that one."))]
    official = f"https://support.microsoft.com/help/{kb[2:]}"
    parts = [f"<h2>{L(lang, 'En corto', 'In short')}</h2>" + ul(facts),
             f'<p><a class="action-button" href="{official}" rel="noopener" target="_blank">{L(lang, "Problemas conocidos, en Microsoft", "Known issues, at Microsoft")}</a> <a href="https://catalog.update.microsoft.com/Search.aspx?q={kb}" rel="noopener" target="_blank">{L(lang, "Descargarla del catálogo", "Download it from the catalogue")}</a></p>']
    if hits:
        parts.append(f"<h2>{L(lang, 'Fallos explotados que corrige', 'Exploited flaws it fixes')}</h2>" + k.table([L(lang, "Vulnerabilidad", "Vulnerability"), L(lang, "En la lista desde", "Listed since"), L(lang, "Qué permite", "What it allows")],
                     [[f'<a href="{CVE}{c}" target="_blank" rel="noopener">{c}</a><br>{html.escape(data["cves"][c][0])}', data["cves"][c][1], impact(info[c][1], lang) if c in info else "—"] for c in hits]))
    if len(info) > 5:
        by = Counter(v[1] for v in info.values())
        parts.append(f"<h2>{L(lang, 'Qué tipo de fallos corrige', 'What kind of flaws it fixes')}</h2>" + k.table([L(lang, "Tipo", "Type"), L(lang, "Fallos", "Flaws"), L(lang, "Críticos", "Critical"), L(lang, "Qué significa", "What it means")],
                     [[impact(t, lang), n(c), str(sum(v[1] == t and v[2] == "Critical" for v in info.values())), MEANS[t][lang == "en"]] for t, c in by.most_common()]))
    if remote and len(info) > 5:
        parts.append(f"<h2>{L(lang, 'Los que se alcanzan por red, sin cuenta y sin clic', 'The ones reachable over the network, without an account or a click')}</h2><p>" + L(lang, f"Son {n(len(remote))} de {n(len(info))}, según la puntuación CVSS de Microsoft. Pesan más en un servidor expuesto. Muchos necesitan un rol concreto: si no lo tienes instalado, no te afectan.", f"They are {n(len(remote))} of {n(len(info))}, going by Microsoft’s CVSS score. They matter more on an exposed server. Many need a particular role: if it is not installed, they do not affect you.") + "</p>"
                     + k.table([L(lang, "Vulnerabilidad", "Vulnerability"), L(lang, "Componente", "Component"), L(lang, "Qué permite", "What it allows"), "CVSS"], [[f'<a href="{CVE}{c}" target="_blank" rel="noopener">{c}</a>', html.escape(info[c][0]), impact(info[c][1], lang), number(info[c][3], lang)] for c in remote[:12]]))
        if len(remote) > 12:
            parts.append(f"<p>{L(lang, 'La tabla enseña los 12 con más puntuación.', 'The table shows the 12 with the highest score.')}</p>")
    areas = Counter(v[0] for v in info.values())
    todo = [(sum(c for a, c in areas.items() if any(w in a for w in words)), es, en) for words, es, en in TESTS]
    todo = [x for x in sorted(todo, key=lambda x: -x[0]) if x[0]][:8]
    if todo:
        parts.append(f"<h2>{L(lang, 'Qué probar después de instalarla', 'What to test after installing it')}</h2><p>" + L(lang, "Lo hemos ordenado por la cantidad de fallos que toca en cada componente. No significa que vaya a fallar: es por dónde empezar a mirar. Salta lo que no uses.", "Sorted by how many flaws it touches in each component. It does not mean it will break: it is where to start looking. Skip what you do not use.") + "</p>"
                     + ul([f"{x[1] if lang == 'es' else x[2]} <em>({n(x[0])} {L(lang, 'fallo' if x[0] == 1 else 'fallos', 'flaw' if x[0] == 1 else 'flaws')})</em>" for x in todo]))
    parts.append(f"<h2>{L(lang, 'Comprobar que está instalada', 'Check that it is installed')}</h2><p>{L(lang, 'Mejor por la compilación que por el KB: si después entra otra acumulativa, el KB puede dejar de salir. Solo lee:', 'The build is a better check than the KB: when a later cumulative update goes in, the KB may stop being listed. Read-only:')}</p>"
                 + code(f"$v = Get-ItemProperty 'HKLM:\\SOFTWARE\\Microsoft\\Windows NT\\CurrentVersion'\n\"$($v.CurrentBuild).$($v.UBR)\"\n[int]$v.CurrentBuild -eq {s['build']} -and $v.UBR -ge {rev}")
                 + f"<p>{L(lang, 'Si la última línea dice', 'If the last line says')} <code>True</code>, {L(lang, 'la tienes, o tienes una posterior.', 'you have it, or a later one.')}</p>")
    old = ident == "ws2016"  # Its servicing stack update comes apart, so wusa still works.
    parts.append(f"<h2>{L(lang, 'Si hay que quitarla', 'If you have to remove it')}</h2><p>" + L(lang, f"Quitarla devuelve {'el fallo que corrige' if count == 1 else f'los {n(count)} fallos que corrige'}. Busca antes el problema en la página de Microsoft, y haz una copia que sepas restaurar.", f"Removing it brings back {'the flaw it fixes' if count == 1 else f'the {n(count)} flaws it fixes'}. Look for the problem on Microsoft’s page first, and take a backup you know how to restore.")
                 + " " + (L(lang, "En Windows Server 2016 se quita con <code>wusa</code>, y pide reiniciar:", "On Windows Server 2016 it is removed with <code>wusa</code>, and it asks for a restart:") if old else L(lang, "El paquete lleva también la actualización de la pila de servicio, así que <code>wusa /uninstall</code> no sirve: se quita con DISM, por el nombre del paquete.", "The package also carries the servicing stack update, so <code>wusa /uninstall</code> does not work: it is removed with DISM, by package name.")) + "</p>"
                 + (code(f"wusa /uninstall /kb:{kb[2:]}") if old else code(f"# {L(lang, 'Solo lee: busca el paquete acumulativo', 'Read-only: find the cumulative package')}\nGet-WindowsPackage -Online | Where-Object PackageName -like '*RollupFix*{s['build']}.{rev}*' | Select-Object PackageName, PackageState")
                 + f"<p>{L(lang, 'Con ese nombre,', 'With that name,')} <code>Remove-WindowsPackage -Online -PackageName …</code> {L(lang, 'la quita y pide reiniciar.', 'removes it and asks for a restart.')}</p>"))
    prior = f"<code>{s['build']}.{before[0]}</code> ({k.link(before[2])}, {before[1]})"
    parts.append(f"<h2>{L(lang, 'De dónde sale y qué no cubre', 'Where this comes from and what it does not cover')}</h2>" + ul([
        L(lang, f"Los fallos son los que Microsoft da por corregidos en esta compilación y no en la de seguridad anterior, {prior}.", f"The flaws are the ones Microsoft says are fixed in this build and not in the previous security one, {prior}."),
        L(lang, "El tipo, el componente y la puntuación salen de la <a href=\"https://msrc.microsoft.com/update-guide\" target=\"_blank\" rel=\"noopener\">guía de actualizaciones de seguridad de Microsoft</a>; los explotados, de <a href=\"https://www.cisa.gov/known-exploited-vulnerabilities-catalog\" target=\"_blank\" rel=\"noopener\">CISA</a>. Un programa lo cruza cada día.", "Type, component and score come from <a href=\"https://msrc.microsoft.com/update-guide\" target=\"_blank\" rel=\"noopener\">Microsoft’s Security Update Guide</a>; the exploited ones, from <a href=\"https://www.cisa.gov/known-exploited-vulnerabilities-catalog\" target=\"_blank\" rel=\"noopener\">CISA</a>. A program matches them every day."),
        L(lang, "No hemos instalado esta actualización. Los problemas conocidos solo los publica Microsoft.", "We have not installed this update. Only Microsoft publishes the known issues.")]))
    parts.append(f"<h2>{L(lang, 'Siguiente paso', 'Next step')}</h2>" + cards([
        (f"/{VERSION[ident][lang]}/", name, L(lang, "Todas sus compilaciones y qué le falta a cada una.", "All its builds and what each one is missing.")),
        (L(lang, "/es/comprobador-versiones/", "/en/version-checker/"), L(lang, "Comprueba todos tus servidores", "Check all your servers"), L(lang, "Pega la lista y mira cuáles van por detrás. Gratis.", "Paste the list and see which are behind. Free.")),
        (L(lang, "/es/vigilancia/", "/en/watch/"), L(lang, "Recibe un aviso", "Get an alert"), L(lang, "Un correo cuando a tus versiones les falte un fallo explotado nuevo.", "An email when your versions lack the fix for a newly exploited flaw."))]))
    meta = {"title": f"{kb}: {name}, {L(lang, 'compilación', 'build')} {build}", "h1": L(lang, f"{kb} para {name}: qué corrige y qué probar", f"{kb} for {name}: what it fixes and what to test"), "crumb": kb, "kicker": k.T[lang]["kicker"],
            "desc": L(lang, f"{kb} deja {name} en la {build}. Corrige {n(count)} {'fallo' if count == 1 else 'fallos'}{', ' + str(len(hits)) + (' explotado' if len(hits) == 1 else ' explotados') if hits else ''}. Qué componentes toca, cómo comprobarla y si hay otra más nueva.", f"{kb} takes {name} to {build}. It fixes {n(count)} {'flaw' if count == 1 else 'flaws'}{', ' + str(len(hits)) + ' exploited' if hits else ''}. Which components it touches, how to check it and whether there is a newer one."),
            "deck": L(lang, "Los fallos que corrige, por dónde empezar a probar y cómo saber si la tienes.", "The flaws it fixes, where to start testing and how to know whether you have it.")}
    return strip_ads(k.wrap(lang, kb_route(kb), meta, "\n".join(parts), max(date, last[1])))


def cve_page(data, fixes, details, cve, lang):
    title, listed, ransom = data["cves"][cve]
    component, kind, severity, score, remote = details["cves"][cve]
    rows, first, checks = [], None, []
    for i, ident in enumerate(fixes["servers"]):
        s, rev = data["servers"][ident], fixes["cves"].get(cve, [0] * 4)[i]
        rel = next((r for r in s["releases"] if r[0] == rev), None)
        if rel:
            first = min(first or rel[1], rel[1])
            checks.append(f"{s['build']} = {rev}")
        rows.insert(0, [f"Windows Server {k.NAMES[ident]}", f"<code>{s['build']}.{rev}</code>" if rev else L(lang, "No consta", "Not listed"), k.link(rel[2]) if rel else "—", rel[1] if rel else "—"])
    gap = (dt.date.fromisoformat(listed) - dt.date.fromisoformat(first)).days if first else None
    when = "" if gap is None else L(lang, f"CISA lo añadió a su lista {'el mismo día que salió el parche' if gap == 0 else f'{gap} días después del primer parche' if gap > 0 else f'{-gap} días antes del parche'}.", f"CISA added it to its list {'on the day the patch came out' if gap == 0 else f'{gap} days after the first patch' if gap > 0 else f'{-gap} days before the patch'}.")
    facts = [f"<strong>{impact(kind, lang)}</strong>. {MEANS[kind][lang == 'en']}",
             L(lang, f"Componente: <strong>{html.escape(component)}</strong>. Si no usas ese componente o ese rol, mira en la ficha de Microsoft si te afecta igualmente.", f"Component: <strong>{html.escape(component)}</strong>. If you do not use that component or role, see on Microsoft’s page whether it affects you anyway."),
             L(lang, f"Gravedad según Microsoft: {'crítica' if severity == 'Critical' else 'importante'}. CVSS {number(score, lang)}.", f"Severity according to Microsoft: {severity.lower()}. CVSS {score}.") + " " + (L(lang, "Se alcanza por red, sin cuenta y sin que nadie haga clic.", "It is reachable over the network, without an account and without anyone clicking.") if remote else L(lang, "Necesita algo más que acceso por red: una cuenta, acceso al equipo o que alguien haga clic.", "It needs more than network access: an account, access to the machine or someone clicking.")),
             L(lang, f"<strong>Se está explotando.</strong> Está en la lista de CISA desde el {k.long_date(listed, lang)}. {when}", f"<strong>It is being exploited.</strong> On CISA’s list since {k.long_date(listed, lang)}. {when}") + (L(lang, " Se ha usado en ransomware.", " It has been used in ransomware.") if ransom else "")]
    parts = [f"<h2>{L(lang, 'En corto', 'In short')}</h2>" + ul(facts), f'<p><a class="action-button" href="{CVE}{cve}" rel="noopener" target="_blank">{L(lang, "Ficha oficial de Microsoft", "Official Microsoft page")}</a></p>',
             f"<h2>{L(lang, 'Desde qué compilación está corregido', 'From which build it is fixed')}</h2>" + k.table(["Windows Server", L(lang, "Corregido en", "Fixed in"), L(lang, "Actualización", "Update"), L(lang, "Fecha", "Date")], rows)
             + f"<p>{L(lang, 'Vale esa compilación o cualquiera posterior. «No consta» quiere decir que Microsoft no publica una corrección para esa versión, normalmente porque no está afectada.', 'That build or any later one is enough. “Not listed” means that Microsoft publishes no fix for that version, usually because it is not affected.')}</p>"]
    if checks:
        script = ("$fixed = @{ " + "; ".join(checks) + " }\n$v = Get-ItemProperty 'HKLM:\\SOFTWARE\\Microsoft\\Windows NT\\CurrentVersion'\n$need = $fixed[[int]$v.CurrentBuild]\n"
                  + f"if (-not $need) {{ '{L(lang, 'Esta version no esta en la tabla', 'This version is not in the table')}' }}\nelseif ($v.UBR -ge $need) {{ '{L(lang, 'Corregido', 'Fixed')}' }}\nelse {{ \"{L(lang, 'Falta', 'Missing')}: $($v.CurrentBuild).$need\" }}")
        parts.append(f"<h2>{L(lang, 'Comprobar un servidor', 'Check a server')}</h2><p>{L(lang, 'Copia y pega en PowerShell. Solo lee:', 'Copy and paste into PowerShell. Read-only:')}</p>" + code(script) + f"<p>{L(lang, 'Con hotpatch, el número puede ser más bajo y estar corregido igualmente.', 'With hotpatch, the number can be lower and still be fixed.')}</p>")
    parts.append(f"<h2>{L(lang, 'Si no puedes parchear hoy', 'If you cannot patch today')}</h2>" + ul([
        L(lang, "Mira en la ficha de Microsoft si publica una medida temporal. Si no la hay, no te fíes de un truco de un foro.", "See on Microsoft’s page whether it publishes a workaround. If there is none, do not trust a trick from a forum."),
        L(lang, "Quita la exposición: que el servicio no sea accesible desde internet ni desde redes de usuarios.", "Remove the exposure: the service should not be reachable from the internet or from user networks.") if remote else L(lang, "Reduce quién puede entrar al servidor: cuentas con acceso, escritorio remoto y cuentas de servicio.", "Reduce who can get into the server: accounts with access, Remote Desktop and service accounts."),
        L(lang, "Apunta la fecha en la que lo vas a cerrar y quién responde. Una excepción sin fecha no se cierra.", "Write down the date on which you will close it and who owns it. An exception without a date never closes.")]))
    parts.append(f"<h2>{L(lang, 'De dónde sale y qué no cubre', 'Where this comes from and what it does not cover')}</h2>" + ul([
        L(lang, "Microsoft, para el componente, la gravedad y las compilaciones; <a href=\"https://www.cisa.gov/known-exploited-vulnerabilities-catalog\" target=\"_blank\" rel=\"noopener\">CISA</a>, para la explotación. Se revisa cada día.", "Microsoft, for the component, severity and builds; <a href=\"https://www.cisa.gov/known-exploited-vulnerabilities-catalog\" target=\"_blank\" rel=\"noopener\">CISA</a>, for the exploitation. Reviewed every day."),
        L(lang, "No hemos reproducido el ataque ni damos instrucciones para hacerlo. Esta página sirve para saber si te falta el parche.", "We have not reproduced the attack and we give no instructions for it. This page is for knowing whether you lack the patch.")]))
    parts.append(f"<h2>{L(lang, 'Siguiente paso', 'Next step')}</h2>" + cards([
        (f"/{k.SRC[lang]}/", L(lang, "Todos los explotados", "All the exploited ones"), L(lang, "Escribe tu compilación y mira cuáles te faltan.", "Enter your build and see which ones you lack.")),
        (L(lang, "/es/comprobador-versiones/", "/en/version-checker/"), L(lang, "Comprueba todos tus servidores", "Check all your servers"), L(lang, "Pega la lista. Gratis.", "Paste the list. Free.")),
        (L(lang, "/es/vigilancia/", "/en/watch/"), L(lang, "Entérate del siguiente", "Hear about the next one"), L(lang, "Un correo cuando afecte a tus versiones.", "An email when it affects your versions."))]))
    short = html.escape(component)
    meta = {"title": L(lang, f"{cve}: comprobar si tu Windows Server está corregido", f"{cve}: check whether your Windows Server is fixed"), "h1": L(lang, f"{cve} en Windows Server: qué es y cómo saber si te falta el parche", f"{cve} on Windows Server: what it is and how to know if you lack the patch"), "crumb": cve, "kicker": L(lang, "Fallo explotado · Datos diarios", "Exploited flaw · Daily data"),
            "desc": L(lang, f"{cve} ({short}) se está explotando. Compilación y KB que lo corrigen en cada Windows Server, y un comando de solo lectura para comprobarlo.", f"{cve} ({short}) is being exploited. The build and KB that fix it on each Windows Server, and a read-only command to check."),
            "deck": L(lang, "La compilación que lo corrige en cada versión y un comando para comprobarlo.", "The build that fixes it on each version and a command to check it.")}
    return strip_ads(k.wrap(lang, cve_route(cve), meta, "\n".join(parts), max(listed, first or listed)))


def builds_page(data, more, support, kbs, lang):
    day, rows = data["version"], []
    state = lambda end: (L(lang, "Sin soporte desde ", "Unsupported since ") if end < day else L(lang, "Hasta ", "Until ")) + end if end else L(lang, "Con soporte", "Supported")
    for p in sorted(support["windowsServer"], key=lambda p: p["end"] or "9", reverse=True):
        s = data["servers"].get(p["id"])
        last = [r for r in s["releases"] if r[3]][-1] if s else None
        name = f'<a href="/{VERSION[p["id"]][lang]}/">{p["name"]}</a>' if s else p["name"]
        rows.append([name, f"<code>{p['build']}</code>" if p.get("build") else "—", f"<code>{p['build']}.{last[0]}</code><br>{k.link(last[2])}, {last[1]}" if last else "—", state(p["end"])])
    client = []
    for p in support["windowsClient"]:
        c = more["client"].get(p.get("release")) if p.get("os") == 11 and not p.get("ltsc") else None
        last = [r for r in c["releases"] if r[3]][-1] if c else None
        client.append([p["name"], f"<code>{p['build']}</code>", f"<code>{p['build']}.{last[0]}</code><br>{k.link(last[2])}, {last[1]}" if last else "—", state(p["end"])])
    texts = {"bad": L(lang, "Escribe un número como 20348.6016, 10.0.26100.34034, 16.0.4335.5 (SQL Server) o 15.2.2956.6 (Exchange).", "Enter a number such as 20348.6016, 10.0.26100.34034, 16.0.4335.5 (SQL Server) or 15.2.2956.6 (Exchange)."), "fail": L(lang, "No se han podido cargar los datos. Recarga la página.", "The data could not be loaded. Reload the page."), "none": L(lang, "Ese número no está en nuestras tablas. Puede ser una versión preliminar o muy antigua.", "That number is not in our tables. It may be a preview or a very old version."),
             "exact": L(lang, "Es {k}, del {d}.", "It is {k}, from {d}."), "near": L(lang, "Ese número no sale en la lista de Microsoft. La publicada justo antes es {b} ({k}, del {d}).", "That number is not on Microsoft’s list. The one published just before is {b} ({k}, from {d})."), "hot": L(lang, "Es un hotpatch. Lleva las mismas correcciones que la {b}.", "It is a hotpatch. It has the same fixes as {b}."),
             "miss": L(lang, "Correcciones de seguridad que le faltan: {n}. De fallos explotados: {x}. La última es {b} ({k}).", "Security fixes it lacks: {n}. For exploited flaws: {x}. The latest is {b} ({k})."), "ok": L(lang, "No le falta ninguna corrección de seguridad.", "It lacks no security fixes."), "base": L(lang, "Falta la parte de detrás del punto. Sin ella solo se sabe la versión, no los parches.", "The part after the dot is missing. Without it only the version is known, not the patches."), "end": L(lang, "Fin de soporte: {d}.", "End of support: {d}."), "same": L(lang, "o", "or"), "from": L(lang, "Actualización de seguridad de {d}.", "Security update of {d}."), "older": L(lang, "Ese número exacto no está en nuestros datos: guardamos las últimas actualizaciones de seguridad.", "That exact number is not in our data: we keep the latest security updates."),
             "top": L(lang, "La última de seguridad de Exchange es la {b}.", "The latest Exchange security one is {b}."), "sql": L(lang, "Última de seguridad: {c} en la rama CU y {g} en la rama GDR.", "Latest security ones: {c} on the CU branch and {g} on the GDR branch.")}
    content = f"""<form id="find" class="version-check"><label for="q">{L(lang, "Número de compilación", "Build number")}</label><input id="q" class="build-input" autocomplete="off" required placeholder="20348.5761"><div class="version-actions"><button class="action-button" type="submit">{L(lang, "Traducir", "Translate")}</button></div></form><p>{L(lang, "Se busca en tu navegador: no se envía nada.", "It is searched in your browser: nothing is sent.")}</p><div id="answer" tabindex="-1" aria-live="polite"></div>
<h2>{L(lang, "Cómo se lee el número", "How to read the number")}</h2><p>{L(lang, "En <code>10.0.20348.6019</code>, <code>20348</code> es la versión de Windows y <code>6019</code>, la revisión. La versión no cambia nunca al parchear; la revisión sube con cada actualización. Dos productos pueden compartir número: <code>26100</code> es Windows Server 2025 y también Windows 11 24H2.", "In <code>10.0.20348.6019</code>, <code>20348</code> is the Windows version and <code>6019</code>, the revision. The version never changes when you patch; the revision goes up with each update. Two products can share a number: <code>26100</code> is Windows Server 2025 and also Windows 11 24H2.")}</p>
<h2>Windows Server</h2>{k.table([L(lang, "Versión", "Version"), L(lang, "Compilación", "Build"), L(lang, "Última de seguridad", "Latest security one"), L(lang, "Soporte", "Support")], rows)}
<h2>Windows 11 {L(lang, "y", "and")} Windows 10</h2>{k.table([L(lang, "Versión", "Version"), L(lang, "Compilación", "Build"), L(lang, "Última de seguridad", "Latest security one"), L(lang, "Soporte (Enterprise)", "Support (Enterprise)")], client)}
<h2>SQL Server {L(lang, "y", "and")} Exchange</h2><p>{L(lang, "Usan sus propios números, y el buscador de arriba también los entiende. El historial está en las páginas de <a href='/es/parches-sql-server/'>SQL Server</a> y <a href='/es/parches-exchange-server/'>Exchange</a>.", "They use their own numbers, and the box above understands them too. The history is on the <a href='/en/sql-server-patches/'>SQL Server</a> and <a href='/en/exchange-server-patches/'>Exchange</a> pages.").replace("'", '"')}</p>
<h2>{L(lang, "Ver el tuyo", "See yours")}</h2><p>{L(lang, "Pulsa Windows+R y escribe <code>winver</code>, o usa PowerShell. Solo lee:", "Press Windows+R and type <code>winver</code>, or use PowerShell. Read-only:")}</p>{code(k.CHECK)}<p>{L(lang, "<code>systeminfo</code> y <code>[Environment]::OSVersion</code> no enseñan la revisión: con ellos no sabrás si falta un parche.", "<code>systeminfo</code> and <code>[Environment]::OSVersion</code> do not show the revision: they will not tell you whether a patch is missing.")}</p>
<h2>{L(lang, "Actualizaciones recientes de Windows Server, una a una", "Recent Windows Server updates, one by one")}</h2>{k.table([L(lang, "Fecha", "Date"), L(lang, "Actualización", "Update"), "Windows Server", L(lang, "Compilación", "Build"), L(lang, "Fallos", "Flaws")], [[r[1], k.link(kb), k.NAMES[i], f"<code>{data['servers'][i]['build']}.{r[0]}</code>", k.T[lang]["n"](r[3])] for kb, w in sorted(kbs.items(), key=lambda x: (x[1][0][1][1], x[0]), reverse=True) for i, r in w])}
<h2>{L(lang, "De dónde sale", "Where this comes from")}</h2><p>{L(lang, 'De las listas de versiones de <a href="https://learn.microsoft.com/en-us/windows/release-health/windows-server-release-info" target="_blank" rel="noopener">Windows Server</a> y <a href="https://learn.microsoft.com/en-us/windows/release-health/windows11-release-information" target="_blank" rel="noopener">Windows 11</a> de Microsoft. Se actualiza sola cada día. El historial empieza en junio de 2021 para Windows Server y en octubre de 2025 para Windows 11.', 'From Microsoft’s release lists for <a href="https://learn.microsoft.com/en-us/windows/release-health/windows-server-release-info" target="_blank" rel="noopener">Windows Server</a> and <a href="https://learn.microsoft.com/en-us/windows/release-health/windows11-release-information" target="_blank" rel="noopener">Windows 11</a>. It updates itself every day. The history starts in June 2021 for Windows Server and October 2025 for Windows 11.')}</p>
<h2>{L(lang, "Siguiente paso", "Next step")}</h2>{cards([(L(lang, "/es/comprobador-versiones/", "/en/version-checker/"), L(lang, "Comprueba una lista entera", "Check a whole list"), L(lang, "Todos tus servidores a la vez. Gratis.", "All your servers at once. Free.")), (f"/{LOOKUP[lang]}/", L(lang, "Buscar un KB o un CVE", "Look up a KB or a CVE"), L(lang, "Qué corrige y dónde está arreglado.", "What it fixes and where it is fixed.")), (f"/{k.DST[lang]}/", L(lang, "Parches de este mes", "This month’s patches"), L(lang, "Qué instalar en cada versión.", "What to install on each version."))])}
<script type="module">
const L = {json.dumps(texts, ensure_ascii=False)}, NAME = {json.dumps({i: "Windows Server " + x for i, x in k.NAMES.items()})}, $ = (id) => document.getElementById(id), out = $("answer"), lang = document.documentElement.lang;
const el = (t, x) => {{ const n = document.createElement(t); n.textContent = x; return n; }}, put = (t, o) => t.replace(/\\{{(\\w)\\}}/g, (_, x) => o[x]), get = (f) => fetch("/assets/data/" + f + ".json").then((r) => {{ if (!r.ok) throw 0; return r.json(); }});
let data;
async function run(q) {{
  const other = /^(1[4-7])\\.(0)\\.(\\d{{4}})\\.(\\d+)$|^(15)\\.0?([12])\\.(\\d{{3,4}})\\.(\\d+)$/.exec(q.replace(/\\s/g, ""));
  if (other) {{
    try {{ data ||= await Promise.all([get("exposure"), get("patches"), get("support-dates")]); }} catch {{ return out.replaceChildren(el("p", L.fail)); }}
    const p = data[1], show = (t, x) => {{ out.replaceChildren(el("h2", t), ...x.map((v) => el("p", v))); out.focus(); window.caCount?.("uso"); }};
    if (other[5]) {{ const b = [15, +other[6], +other[7], +other[8]].join("."), r = p.exchange.find((x) => x[2] === b), top = p.exchange.find((x) => x[4]); return show(r ? r[0] : "Exchange Server " + (other[6] === "1" ? "2016" : "2019 / SE"), [r ? put(L.from, {{ d: r[1] }}) : L.older, put(L.top, {{ b: `${{top[2]}} (${{top[0]}})` }})]); }}
    const v = {{ 17: "2025", 16: "2022", 15: "2019", 14: "2017" }}[other[1]], t = p.sql[v], hit = Object.entries(t).flatMap(([k, l]) => l.filter((x) => x[0] === q.trim()).map((x) => [k, x]))[0];
    return show("SQL Server " + v + (hit ? ` (${{hit[0]}})` : ""), [hit ? put(L.from, {{ d: hit[1][1] + ", " + hit[1][2] }}) : L.older, put(L.sql, {{ c: `${{t.CU[0][0]}} (${{t.CU[0][2]}})`, g: `${{t.GDR[0][0]}} (${{t.GDR[0][2]}})` }})]);
  }}
  const m = /^(?:10\\.0\\.)?(\\d{{4,5}})(?:\\.(\\d{{1,6}}))?$/.exec(q.replace(/\\s/g, ""));
  if (!m) return out.replaceChildren(el("p", L.bad));
  try {{ data ||= await Promise.all([get("exposure"), get("patches"), get("support-dates")]); }} catch {{ return out.replaceChildren(el("p", L.fail)); }}
  const [e, p, s] = data, base = +m[1], rev = m[2] === undefined ? null : +m[2], found = []; let names = [...s.windowsServer, ...s.windowsClient].filter((x) => x.build === base);
  let lists = [...Object.entries(e.servers).map(([i, x]) => [NAME[i], x]), ...Object.entries(p.client).map(([v, x]) => ["Windows 11 " + v, x])].filter(([, x]) => x.build === base);
  if (!names.length && !lists.length) return out.replaceChildren(el("p", L.none));
  // 26100 is a server and a client: when the revision belongs to only one, the other is left out.
  const own = lists.filter(([, x]) => x.releases.some((r) => r[0] === rev) || (x.hotpatch || []).some((h) => h[0] === rev));
  if (own.length) lists = own; else if (lists.length > 1) lists = [lists.reduce((a, b) => (Math.abs(b[1].releases.at(-1)[0] - rev) < Math.abs(a[1].releases.at(-1)[0] - rev) ? b : a))];
  if (rev !== null && lists.length === 1 && names.length > 1) {{ const n = names.filter((x) => x.name === lists[0][0]); if (n.length) names = n; }}
  found.push(el("h2", names.map((x) => x.name).join(` ${{L.same}} `) || lists[0][0]));
  if (rev === null) found.push(el("p", L.base));
  for (const [name, x] of rev === null ? [] : lists) {{
    const last = x.releases.filter((r) => r[3]).at(-1), hot = (x.hotpatch || []).find((h) => h[0] === rev), eff = hot ? hot[1] : rev, prior = x.releases.filter((r) => r[0] <= rev).at(-1), say = [];
    if (hot) say.push(put(L.hot, {{ b: base + "." + hot[1] }})); else if (prior) say.push(put(prior[0] === rev ? L.exact : L.near, {{ b: base + "." + prior[0], k: prior[2], d: prior[1] }}));
    const n = x.releases.filter((r) => r[0] > eff).reduce((a, r) => a + r[3], 0);
    say.push(n ? put(L.miss, {{ n: n.toLocaleString(lang), x: x.exploited.filter((r) => r[1] > eff).length, b: base + "." + last[0], k: last[2] }}) : L.ok);
    if (lists.length > 1) found.push(el("h3", name)); found.push(el("p", say.join(" ")));
  }}
  for (const x of names) if (x.end) found.push(el("p", x.name + ". " + put(L.end, {{ d: x.end }})));
  out.replaceChildren(...found); out.focus(); window.caCount?.("uso");
}}
$("find").addEventListener("submit", (e) => {{ e.preventDefault(); run($("q").value.trim()); }});
const hash = () => {{ const q = decodeURIComponent(location.hash.slice(1)); if (/^[\\d.]+$/.test(q)) {{ $("q").value = q; run(q); }} }}; addEventListener("hashchange", hash); hash();
</script>"""
    meta = {"title": L(lang, "Números de compilación de Windows Server y Windows 11", "Windows Server and Windows 11 build numbers"), "h1": L(lang, "Números de compilación de Windows: qué versión es y qué parches le faltan", "Windows build numbers: which version it is and which patches it lacks"), "crumb": L(lang, "Números de compilación", "Build numbers"), "kicker": k.T[lang]["kicker"],
            "desc": L(lang, "Tabla de compilaciones de Windows Server, Windows 11 y Windows 10. Escribe un número como 20348.5761 y mira qué versión es, su KB, su fecha y qué le falta.", "Table of builds for Windows Server, Windows 11 and Windows 10. Enter a number such as 20348.5761 to see the version, KB, date and what it lacks."),
            "deck": L(lang, "Escribe el número y mira qué versión es, de qué día y qué correcciones le faltan.", "Enter the number and see which version it is, from which day and which fixes it lacks.")}
    return k.wrap(lang, BUILDS, meta, content, day)


def internal(page, lang, kbs, cves, own=""):
    """Send links about updates and flaws that have a page here to that page."""
    for kb in kbs:
        if kb != own:
            page = page.replace(f'<a href="https://support.microsoft.com/help/{kb[2:]}" target="_blank" rel="noopener">{kb}</a>', f'<a href="/{kb_route(kb)[lang]}/">{kb}</a>')
    for c in cves:
        if c != own:
            page = page.replace(f'<a href="{CVE}{c}" target="_blank" rel="noopener">{c}</a>', f'<a href="/{cve_route(c)[lang]}/">{c}</a>')
    return page


def build(data):
    read = lambda name: json.loads((k.ROOT / f"assets/data/{name}.json").read_text("utf-8"))
    fixes, details, more, support = read("fixes"), read("details"), read("patches"), read("support-dates")
    kbs, cves, files, routes = updates(data), exploited(data, details), {}, [BUILDS]
    for lang in ("es", "en"):
        files[f"{BUILDS[lang]}/index.html"] = internal(builds_page(data, more, support, kbs, lang), lang, kbs, cves)
        for kb, where in kbs.items():
            files[f"{kb_route(kb)[lang]}/index.html"] = internal(kb_page(data, fixes, details, kb, where, lang), lang, kbs, cves, kb)
        for c in cves:
            files[f"{cve_route(c)[lang]}/index.html"] = internal(cve_page(data, fixes, details, c, lang), lang, kbs, cves, c)
    return files, routes + [kb_route(x) for x in kbs] + [cve_route(x) for x in cves], lambda page, lang: internal(page, lang, kbs, cves)
