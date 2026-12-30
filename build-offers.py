#!/usr/bin/env python3
"""Put one fitting paid tool at the end of each guide and tool page. Run it after the other builders; --check only looks.

The page keeps its free answer. The block says that it is paid, what it costs and when it is not needed.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
# product: price, then (page, name, what it adds, when not to buy) in each language
PRODUCTS = {
    "salida-2016": (69, ("/es/kit-salida-windows-server-2016/", "Kit de salida de Windows Server 2016", "Lee qué hace cada servidor y quién lo usa, propone el orden en un PDF y te dice qué falta antes de apagar el viejo.", "Con uno o dos servidores te basta esta página."), ("/en/windows-server-2016-exit-kit/", "Windows Server 2016 exit kit", "It reads what each server does and who uses it, proposes the order in a PDF and tells you what is missing before you switch the old one off.", "With one or two servers, this page is enough.")),
    "clientes-antiguos": (49, ("/es/kit-clientes-antiguos/", "Kit de clientes antiguos", "Junta SMBv1, NTLM sin firma y TLS 1.0 de todos tus servidores en un informe: cada equipo una vez y qué puedes cerrar ya.", "Para un solo servidor te basta el script de esta página."), ("/en/old-clients-kit/", "Old clients kit", "It joins SMBv1, unsigned NTLM and TLS 1.0 from all your servers in one report: each device once and what you can close now.", "For a single server, the script on this page is enough.")),
    "revision-2027": (49, ("/es/revision-2027/", "Revisión 2027 de Windows Server", "Mira en cada servidor todo lo que Microsoft cambia en 2027 y comprueba que tu plan lo cubre.", "Si solo te preocupa lo de esta página, no la necesitas."), ("/en/2027-review/", "Windows Server 2027 review", "It checks each server for everything that Microsoft changes in 2027 and whether your plan covers it.", "If you only care about what is on this page, you do not need it.")),
    "informe-exposicion": (49, ("/es/informe-exposicion/", "Informe de exposición", "Lee todos tus servidores y escribe cada mes un PDF con lo que falta, el orden para parchear y lo que ha mejorado.", "Con pocos servidores y nadie a quien informar, te basta lo gratuito."), ("/en/exposure-report/", "Exposure report", "It reads all your servers and writes a PDF every month with what is missing, the patching order and what has improved.", "With few servers and nobody to report to, the free tools are enough.")),
    "comprobador-wsus": (49, ("/es/comprobador-wsus/", "Comprobador de migración de WSUS", "Cruza los equipos de WSUS con tu herramienta nueva y te dice quién se quedaría sin parches.", "Si vas a seguir con WSUS, no lo necesitas."), ("/en/wsus-migration-checker/", "WSUS migration checker", "It matches the computers in WSUS with your new tool and tells you who would be left without patches.", "If you are staying with WSUS, you do not need it.")),
    "kit-dr": (39, ("/es/kit-dr-verificable/", "Kit de DR verificable", "Comprueba que el informe de la prueba de recuperación coincide con las horas anotadas.", "Si aún no has hecho ninguna prueba, empieza por la lista gratuita."), ("/en/verifiable-dr-kit/", "Verifiable DR kit", "It checks that the recovery test report matches the times recorded.", "If you have not run a test yet, start with the free checklist.")),
}
PAGES = {
    "salida-2016": "analisis/fin-soporte-windows-server-2016 analisis/actualizar-windows-server-2016-in-situ analisis/migrar-servidor-archivos analisis/migrar-dhcp-windows-server-2025 versiones/windows-server-2016 recursos/calculadora-esu-windows-server-2016",
    "clientes-antiguos": "analisis/auditar-smb1-windows-server analisis/auditar-tls-antiguo analisis/firma-ntlm-obligatoria-mayo-2027",
    "revision-2027": "analisis/fechas-limite-microsoft-2027 analisis/certificados-secure-boot-windows-server analisis/certificados-windows-update-2027 analisis/entra-connect-sync-abril-2027 analisis/ews-exchange-online-abril-2027 analisis/windows-server-2028-funciones-eliminadas analisis/vbscript-wmic-powershell analisis/fin-soporte-sql-server-2017",
    "informe-exposicion": "parches-windows-server parches-sql-server vulnerabilidades-explotadas-windows-server numeros-compilacion-windows buscador-kb-cve comprobador-versiones systeminfo-parches-pendientes comparar-servidores calendario-de-parcheo estado-parches-microsoft versiones/windows-server-2019 versiones/windows-server-2022 versiones/windows-server-2025",
    "comprobador-wsus": "analisis/sustituir-wsus analisis/wsus-windows-server-2016 analisis/mantenimiento-wsus-lento recursos/calculadora-coste-wsus recursos/inventario-wsus-powershell",
    "kit-dr": "analisis/plan-recuperacion-despues-de-migrar analisis/probar-restauracion-active-directory analisis/revisar-plan-recuperacion-ia analisis/aseguramiento-programa-anual-disaster-recovery analisis/disenar-prueba-disaster-recovery-medir-recuperacion-servicio analisis/expediente-evidencias-disaster-recovery-aar-ip analisis/runbook-test-failover-failback-recuperacion-controlada recursos/lista-comprobacion-dr calculadora-tiempo-de-parada",
}
OLD = re.compile(r"<!--offer-->.*?<!--/offer-->", re.S)


def block(product, n):
    price, text = PRODUCTS[product][0], PRODUCTS[product][1 + n]
    url, name, adds, skip = text
    cost = f"{price} €" if n == 0 else f"€{price}"
    head, more, pay = ("Si son muchos servidores", "Ver qué incluye", "Herramienta de pago") if n == 0 else ("If there are many servers", "See what is included", "Paid tool")
    if product == "kit-dr":
        head = "Si tienes que demostrarlo" if n == 0 else "If you have to prove it"
    return f'<!--offer--><aside class="offer no-print" aria-label="{pay}"><p><strong>{head}: {name}</strong> · {pay}, {cost}</p><p>{adds} {skip}</p><p><a href="{url}">{more}</a></p></aside><!--/offer-->'


def place(page, html_block):
    clean = OLD.sub("", page)
    at = clean.find('<section class="article-continuity"')
    if at < 0:
        end = clean.index("</main>")
        grid = clean.rfind('<div class="start-grid', 0, end)
        at = clean.rfind("<h2", 0, grid) if grid > 0 else clean.rfind("</div>", 0, end)
    return clean[:at] + html_block + clean[at:]


def main():
    bad = []
    for product, slugs in PAGES.items():
        for slug in slugs.split():
            es = ROOT / "es" / slug / "index.html"
            english = re.search(r'hreflang="en" href="https://consolaabierta\.com/([^"]+)"', es.read_text())[1]
            for n, path in enumerate((es, ROOT / english / "index.html")):
                page = path.read_text()
                new = place(page, block(product, n))
                if new != page:
                    bad.append(str(path.relative_to(ROOT)))
                    if "--check" not in sys.argv:
                        path.write_text(new)
    if "--check" in sys.argv and bad:
        sys.exit("Run build-offers.py: " + ", ".join(bad))
    print(len(bad), "pages", "changed" if bad else "changed, all up to date")


main()
