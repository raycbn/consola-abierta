#!/usr/bin/env python3
"""Draw the social image of each tool and product page, and point the page to it. Needs Playwright; run it by hand when a title changes."""
import html
import re
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent
# page: (short title, line below, colour)
PAGES = {
    "es/pruebas-parches-windows-server": ("Parches del mes: ¿instalar o esperar?", "Probados en Windows Server con un dominio", "#2f6f4e"), "en/windows-server-patch-tests": ("This month’s updates: install or wait?", "Tested on Windows Server with a domain", "#2f6f4e"),
    "es/hallazgos": ("Lo que hemos encontrado probando Windows Server", "Errores que puedes repetir", "#24566c"), "en/findings": ("What we found testing Windows Server", "Errors you can repeat", "#24566c"),
    "es/vigilancia-pro": ("Vigilancia Pro", "¿Instalo ya los parches de este mes?", "#a63a22"), "en/watch-pro": ("Watch Pro", "Should I install this month’s updates yet?", "#a63a22"),
    "es/parches-windows-server": ("Parches de Windows Server del mes", "Qué instalar y qué se está explotando", "#24566c"), "en/windows-server-patches": ("This month’s Windows Server patches", "What to install and what is being exploited", "#24566c"),
    "es/parches-sql-server": ("Parches de SQL Server", "CU o GDR: cuál te toca", "#24566c"), "en/sql-server-patches": ("SQL Server patches", "CU or GDR: which one is yours", "#24566c"),
    "es/parches-exchange-server": ("Parches de Exchange Server", "La última de seguridad de cada CU", "#24566c"), "en/exchange-server-patches": ("Exchange Server patches", "The latest security update for each CU", "#24566c"),
    "es/parches-windows-11": ("Parches de Windows 11", "La compilación que debe tener cada versión", "#24566c"), "en/windows-11-patches": ("Windows 11 patches", "The build each version should have", "#24566c"),
    "es/powershell-7-6-versiones": ("PowerShell 7.6: todas las versiones", "Instalador, SHA-256 y cambios", "#24566c"), "en/powershell-7-6-versions": ("PowerShell 7.6: every version", "Installer, SHA-256 and changes", "#24566c"),
    "es/buscador-kb-cve": ("Buscador de KB y CVE", "Qué corrige y si hay algo más nuevo", "#24566c"), "en/kb-cve-lookup": ("KB and CVE lookup", "What it fixes and whether there is something newer", "#24566c"),
    "es/comprobador-versiones": ("¿Qué se queda sin soporte en tus servidores?", "Pega la lista. No sale de tu navegador", "#2f6f4e"), "en/version-checker": ("What loses support on your servers?", "Paste the list. It stays in your browser", "#2f6f4e"),
    "es/vulnerabilidades-explotadas-windows-server": ("Qué fallos explotados le faltan a tu Windows Server", "Datos diarios de Microsoft y CISA", "#a63a22"), "en/exploited-vulnerabilities-windows-server": ("Which exploited flaws your Windows Server lacks", "Daily data from Microsoft and CISA", "#a63a22"),
    "es/vigilancia": ("Un correo cuando a tu lista le falte un parche", "Vigilancia gratuita", "#2f6f4e"), "en/watch": ("An email when your list lacks a patch", "Free watch", "#2f6f4e"),
    "es/conector-ia": ("Tu IA, con fechas y parches comprobados", "Conector gratuito, solo lectura", "#2f6f4e"), "en/ai-connector": ("Your AI, with checked dates and patches", "Free read-only connector", "#2f6f4e"),
    "es/informe-exposicion": ("El informe de parches que puedes enseñar", "PDF con tu marca, comparado cada mes", "#a63a22"), "en/exposure-report": ("The patching report you can show", "A PDF with your brand, compared every month", "#a63a22"),
    "es/kit-salida-windows-server-2016": ("Sal de Windows Server 2016 sabiendo quién lo usa", "Plan en PDF, servidor a servidor", "#a63a22"), "en/windows-server-2016-exit-kit": ("Leave Windows Server 2016 knowing who uses it", "A PDF plan, server by server", "#a63a22"),
    "es/kit-clientes-antiguos": ("Quién usa todavía SMBv1, NTLM y TLS 1.0", "Y qué puedes cerrar ya", "#a63a22"), "en/old-clients-kit": ("Who still uses SMBv1, NTLM and TLS 1.0", "And what you can close now", "#a63a22"),
    "es/revision-2027": ("Qué deja de funcionar en tus servidores en 2027", "Y si tu plan lo cubre", "#a63a22"), "en/2027-review": ("What stops working on your servers in 2027", "And whether your plan covers it", "#a63a22"),
    "es/comprobador-wsus": ("¿Puedes apagar ya WSUS?", "Quién se quedaría sin parches", "#a63a22"), "en/wsus-migration-checker": ("Can you switch WSUS off yet?", "Who would be left without patches", "#a63a22"),
    "es/para-consultores": ("Una revisión de parches para todos tus clientes", "Pack para consultores", "#a63a22"), "en/for-consultants": ("A patching review for all your clients", "Consultant pack", "#a63a22"),
    "es/recursos/calculadora-esu-windows-server-2016": ("Cuánto cuesta la ESU de Windows Server 2016", "Calculadora gratuita", "#2f6f4e"), "en/resources/windows-server-2016-esu-calculator": ("What Windows Server 2016 ESU costs", "Free calculator", "#2f6f4e"),
    "es/numeros-compilacion-windows": ("Números de compilación de Windows", "Qué versión es y qué le falta", "#24566c"), "en/windows-build-numbers": ("Windows build numbers", "Which version it is and what it lacks", "#24566c"),
    "es/systeminfo-parches-pendientes": ("Pega tu systeminfo y mira qué parches faltan", "No sale de tu navegador", "#2f6f4e"), "en/systeminfo-missing-patches": ("Paste your systeminfo and see which patches are missing", "It stays in your browser", "#2f6f4e"),
    "es/comparar-servidores": ("Qué parches tiene un servidor que el otro no", "Dos compilaciones, la diferencia exacta", "#2f6f4e"), "en/compare-servers": ("Which patches one server has and the other lacks", "Two builds, the exact difference", "#2f6f4e"),
    "es/calendario-de-parcheo": ("Tu calendario de parcheo, en un .ics", "A partir del martes de parches", "#2f6f4e"), "en/patching-calendar": ("Your patching calendar, in an .ics", "Starting from Patch Tuesday", "#2f6f4e"),
    "es/calculadora-tiempo-de-parada": ("Cuánta parada te permite tu objetivo", "Con los reinicios de los parches", "#2f6f4e"), "en/downtime-calculator": ("How much downtime your target allows", "Patching restarts included", "#2f6f4e"),
    "es/errores-windows-update": ("Errores de Windows Update", "Qué significa y qué mirar primero", "#2f6f4e"), "en/windows-update-errors": ("Windows Update errors", "What it means and what to look at first", "#2f6f4e"),
    "es/revisar-script-powershell": ("Revisa ese script antes de ejecutarlo", "Tuyo o de una IA. No sale de tu navegador", "#2f6f4e"), "en/review-powershell-script": ("Review that script before you run it", "Yours or an AI’s. It stays in your browser", "#2f6f4e"),
    "es/datos-abiertos": ("Soporte y parches de Microsoft, en abierto", "JSON, CSV, tabla e insignias", "#24566c"), "en/open-data": ("Microsoft support and patches, as open data", "JSON, CSV, table and badges", "#24566c"),
    "es/estado-parches-microsoft": ("El estado de los parches, en cifras", "Qué se corrige y qué se explota", "#a63a22"), "en/state-of-microsoft-patching": ("The state of patching, in figures", "What gets fixed and what is exploited", "#a63a22"),
}
for n in ("2025", "2022", "2019", "2016"):
    PAGES[f"es/versiones/windows-server-{n}"] = (f"Windows Server {n}", "Última compilación, parches y soporte", "#24566c")
    PAGES[f"en/lifecycle/windows-server-{n}"] = (f"Windows Server {n}", "Latest build, patches and support", "#24566c")


def name(page):
    return f"assets/og/tools/{page.replace('/', '-')}.png"


def point(page, text):
    """The page's HTML with its own social image."""
    return re.sub(r"https://consolaabierta\.com/assets/og/[\w./-]+\.png", f"https://consolaabierta.com/{name(page)}", text)


if __name__ == "__main__":
    (ROOT / "assets/og/tools").mkdir(exist_ok=True)
    brand = (ROOT / "assets/brand.svg").read_text("utf-8")
    with sync_playwright() as p:
        browser = p.chromium.launch()
        view = browser.new_page(viewport={"width": 1200, "height": 630})
        for page, (title, line, colour) in PAGES.items():
            view.set_content(f"""<style>*{{margin:0;box-sizing:border-box}}body{{width:1200px;height:630px;background:#f4f5f1;font-family:Inter,sans-serif;color:#1b2730;padding:76px 84px;display:flex;flex-direction:column;border-left:22px solid {colour}}}h1{{font:600 {66 if len(title) < 42 else 58}px/1.1 Gelasio,Georgia,serif;margin-top:auto;max-width:980px}}p{{font-size:32px;color:#4d5a61;margin:26px 0 auto}}div{{display:flex;align-items:center;gap:16px;font-size:26px;font-weight:700}}svg{{width:52px;height:52px}}span{{margin-left:auto;font-weight:400;color:#4d5a61}}</style><h1>{html.escape(title)}</h1><p>{html.escape(line)}</p><div>{brand} Consola Abierta<span>consolaabierta.com</span></div>""")
            view.screenshot(path=str(ROOT / name(page)))
            path = ROOT / page / "index.html"
            path.write_text(point(page, path.read_text("utf-8")), "utf-8")
    print(len(PAGES), "images")
