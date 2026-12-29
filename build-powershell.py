#!/usr/bin/env python3
"""Read the official PowerShell 7.6 and 7.7 releases and build the page with every version.

  python3 build-powershell.py            refresh assets/data/powershell.json and the pages
  python3 build-powershell.py --check    fail when the pages do not match the data file (no network)

Changes come from the project's changelog, hashes from the hashes.sha256 file of each release and dates from the GitHub API.
Where the API cannot be read, dates already in the data file are kept and a new version stops the build.
"""
import html
import importlib.util
import json
import os
import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "assets/data/powershell.json"
REPO = "https://github.com/PowerShell/PowerShell"
RAW = "https://raw.githubusercontent.com/PowerShell/PowerShell/master/CHANGELOG/"
DST = {"es": "es/powershell-7-6-versiones", "en": "en/powershell-7-6-versions"}
FILES = {"x64": "PowerShell-{v}-win-x64.msi", "arm64": "PowerShell-{v}-win-arm64.msi", "x86": "PowerShell-{v}-win-x86.msi", "zip": "PowerShell-{v}-win-x64.zip", "msix": "PowerShell-{v}.msixbundle"}
START = "2026-12-30"  # first day of this page

spec = importlib.util.spec_from_file_location("patches", ROOT / "build-patches.py")
k = importlib.util.module_from_spec(spec)
spec.loader.exec_module(k)
L = lambda lang, es, en: es if lang == "es" else en
key = lambda v: tuple(map(int, v.split(".")))


def get(url, token=False):
    headers = {"User-Agent": "consolaabierta.com"}
    if token and os.environ.get("GH_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["GH_TOKEN"]
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=60) as r:
        return r.read()


def hashes(version):
    raw = get(f"{REPO}/releases/download/v{version}/hashes.sha256")
    text = raw.decode("utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig")
    found = {name.lower(): h.lower() for h, name in re.findall(r"^([0-9a-fA-F]{64}) [ *](\S+)", text, re.M)}
    if not found:
        sys.exit(f"No hashes for {version}")
    return {kind: found[f.format(v=version).lower()] for kind, f in FILES.items() if f.format(v=version).lower() in found}


def refresh():
    old = {x["v"]: x for x in json.loads(DATA.read_text("utf-8"))["versions"]} if DATA.exists() else {}
    dates = {v: x["date"] for v, x in old.items()}
    try:
        for n in (1, 2):
            for r in json.loads(get(f"https://api.github.com/repos/PowerShell/PowerShell/releases?per_page=100&page={n}", token=True)):
                if not r["prerelease"] and not r["draft"]:
                    dates[r["tag_name"].lstrip("v")] = r["published_at"][:10]
    except OSError as e:
        print("GitHub API not read, keeping known dates:", e)
    out = []
    for branch in ("7.6", "7.7"):
        log = get(f"{RAW}{branch}.md").decode("utf-8")
        for v, text in re.findall(r"^## \[(\d+\.\d+\.\d+)\][^\n]*\n(.*?)(?=^## \[|\Z)", log, re.M | re.S):
            if v not in dates:
                if v in old:
                    sys.exit(f"Lost the date of {v}")
                print(f"{v} is in the changelog and not published yet")
                continue
            changes = []
            for head, block in re.findall(r"^### ([^\n]+)\n(.*?)(?=^### |\Z)", text, re.M | re.S):
                if not re.search(r"Test|Build|Documentation|Tools|Code Cleanup", head):
                    changes += re.findall(r"^- (.+?)(?: \(#\d+\)(?: \(#?[^)]*\))?)?\s*$", block, re.M)
            changes = [re.sub(r"^Merged PR \d+: ", "", c) for c in changes]
            sdk = re.search(r"Update to \.NET SDK (\d+\.\d+\.\d+)\b", text)
            out.append({"v": v, "date": dates[v], "sdk": sdk[1] if sdk else (old.get(v) or {}).get("sdk"), "changes": changes, "sha256": (old.get(v) or {}).get("sha256") or hashes(v)})
    out.sort(key=lambda x: key(x["v"]), reverse=True)
    if len([x for x in out if x["v"].startswith("7.6.")]) < 12:
        sys.exit("The changelog format changed")
    DATA.write_text(json.dumps({"source": REPO + "/releases", "versions": out}, ensure_ascii=False, indent=1) + "\n", "utf-8")


def file_row(v, kind, sha, lang):
    name = FILES[kind].format(v=v)
    label = {"x64": "Windows x64 (MSI)", "arm64": "Windows Arm64 (MSI)", "x86": "Windows x86 (MSI)", "zip": L(lang, "Windows x64 (ZIP, sin instalar)", "Windows x64 (ZIP, no install)"), "msix": L(lang, "MSIX, todas las arquitecturas", "MSIX, all architectures")}[kind]
    return [label, f'<a href="{REPO}/releases/download/v{v}/{name}" rel="noopener">{name}</a>', f"<code>{sha}</code>"]


def prose(change):
    return re.sub(r"`([^`]+)`", r'<code style="overflow-wrap:anywhere">\1</code>', html.escape(change, quote=False))


def page(data, lang):
    lts, new = [[x for x in data["versions"] if x["v"].startswith(b)] for b in ("7.6.", "7.7.")]
    top, n = lts[0], len(lts)
    v, day = top["v"], k.long_date(top["date"], lang)
    code = lambda s: f'<div class="article-body"><pre><code>{html.escape(s, quote=False)}</code></pre></div>'
    guide = L(lang, "/es/analisis/powershell-7-6-migracion-empresarial/", "/en/analysis/powershell-7-6-enterprise-migration/")
    note = lambda x: f'{REPO}/releases/tag/v{x["v"]}'
    p = [f'<div class="callout"><strong>{L(lang, "En resumen", "In short")}</strong><p>' + L(lang,
            f'La última es <strong>PowerShell {v}</strong>, publicada el {day}. La rama 7.6 es LTS y tiene soporte hasta el 14 de noviembre de 2028. Para servidores, es la que toca.',
            f'The latest is <strong>PowerShell {v}</strong>, released on {day}. The 7.6 branch is LTS and has support until 14 November 2028. It is the one for servers.') + "</p></div>",
         f'<h2 id="descargar">{L(lang, f"Descargar PowerShell {v}", f"Download PowerShell {v}")}</h2><p>{L(lang, "Son los archivos oficiales de Microsoft en GitHub. La última columna es el SHA-256 que publica el proyecto.", "These are Microsoft’s official files on GitHub. The last column is the SHA-256 the project publishes.")}</p>'
         + k.table([L(lang, "Para", "For"), L(lang, "Archivo", "File"), "SHA-256"], [file_row(v, a, b, lang) for a, b in top["sha256"].items()]),
         f'<h2>{L(lang, "Comprobar e instalar", "Check and install")}</h2><p>{L(lang, "Primero compara el SHA-256. Debe salir True:", "First compare the SHA-256. It must say True:")}</p>'
         + code(f"(Get-FileHash .\\PowerShell-{v}-win-x64.msi -Algorithm SHA256).Hash -eq\n  '{top['sha256']['x64']}'")
         + f'<p>{L(lang, "Instalación silenciosa, con las actualizaciones por Microsoft Update activadas. Como administrador:", "Silent install, with updates through Microsoft Update turned on. As administrator:")}</p>'
         + code(f"Start-Process msiexec.exe -Wait -ArgumentList '/package PowerShell-{v}-win-x64.msi /quiet ADD_PATH=1 USE_MU=1 ENABLE_MU=1'")
         + f'<p>{L(lang, "Y para ver qué versión ha quedado:", "And to see which version you have:")}</p>' + code("& \"$env:ProgramFiles\\PowerShell\\7\\pwsh.exe\" -NoProfile -Command '$PSVersionTable.PSVersion.ToString()'")
         + f'<p>{L(lang, "Con esas opciones también puede llegar por WSUS o Configuration Manager. PowerShell 7 se instala junto a Windows PowerShell 5.1 y no lo sustituye.", "With those options it can also arrive through WSUS or Configuration Manager. PowerShell 7 installs next to Windows PowerShell 5.1 and does not replace it.")}</p>',
         f'<h2 id="todas">{L(lang, "Todas las versiones de PowerShell 7.6", "Every PowerShell 7.6 version")}</h2>'
         + k.table([L(lang, "Versión", "Version"), L(lang, "Fecha", "Date"), "SDK .NET", L(lang, "Instalador x64", "x64 installer")],
                   [[f'<a href="#v{x["v"]}">{x["v"]}</a>', x["date"], x["sdk"] or "—", f'<a href="{REPO}/releases/download/v{x["v"]}/{FILES["x64"].format(v=x["v"])}" rel="noopener">{FILES["x64"].format(v=x["v"])}</a>'] for x in lts])
         + f'<p>{L(lang, f"Van {n} versiones. Microsoft solo da soporte a la última de la rama: si estás en otra, actualiza.", f"That makes {n} versions. Microsoft only supports the latest one of the branch: if you are on another, update.")}</p>']
    if new:
        msi = "x64" in new[0]["sha256"]
        p.append(f'<h2 id="7-7">{L(lang, "¿7.6 o 7.7?", "7.6 or 7.7?")}</h2><p>' + L(lang,
            f'PowerShell 7.7 ya es estable: la última es la {new[0]["v"]}, del {k.long_date(new[0]["date"], lang)}. No es LTS. ', f'PowerShell 7.7 is already stable: the latest is {new[0]["v"]}, from {k.long_date(new[0]["date"], lang)}. It is not LTS. ')
            + ("" if msi else L(lang, "Además, <strong>su publicación no incluye instalador MSI para Windows</strong>, solo MSIX y ZIP. Si despliegas con MSI, quédate en la 7.6.", "Also, <strong>its release has no MSI installer for Windows</strong>, only MSIX and ZIP. If you deploy with MSI, stay on 7.6.")) + "</p>"
            + k.table([L(lang, "Versión", "Version"), L(lang, "Fecha", "Date"), "MSI", "MSIX"], [[f'<a href="{note(x)}" rel="noopener">{x["v"]}</a>', x["date"], L(lang, "Sí", "Yes") if "x64" in x["sha256"] else "No", L(lang, "Sí", "Yes") if "msix" in x["sha256"] else "No"] for x in new]))
    p.append(f'<h2>{L(lang, "¿Y las versiones 7.4 y 7.5?", "What about 7.4 and 7.5?")}</h2><p>' + L(lang, f'Se quedaron sin soporte el 10 de noviembre de 2026. Pasa a la 7.6: aquí está <a href="{guide}">cómo hacer el cambio sin romper tareas programadas</a>.', f'They went out of support on 10 November 2026. Move to 7.6: here is <a href="{guide}">how to change without breaking scheduled tasks</a>.') + "</p>")
    p.append(f'<h2 id="cambios">{L(lang, "Qué cambia en cada una", "What changes in each one")}</h2><p>' + L(lang, "Las notas son las del proyecto, en inglés. Quitamos las de pruebas y empaquetado.", "The notes are the project’s own. We leave out the ones about tests and packaging.") + "</p>")
    for x in lts:
        rows = [f'<li>{prose(c)}</li>' for c in x["changes"][:12]]
        p.append(f'<h3 id="v{x["v"]}">PowerShell {x["v"]}</h3><p>{k.long_date(x["date"], lang)}' + (f' · SDK .NET {x["sdk"]}' if x["sdk"] else "") + f' · <a href="{note(x)}" rel="noopener">{L(lang, "notas oficiales", "official notes")}</a></p>'
                 + (f'<ul lang="en">{"".join(rows)}</ul>' if rows else f'<p>{L(lang, "Solo actualiza .NET y el empaquetado. Aun así conviene instalarla: los parches de .NET llegan así.", "It only updates .NET and packaging. Install it anyway: this is how .NET fixes arrive.")}</p>')
                 + (f'<p><code style="overflow-wrap:anywhere">{FILES["x64"].format(v=x["v"])}</code><br><small>SHA-256 <code style="overflow-wrap:anywhere">{x["sha256"]["x64"]}</code></small></p>' if x is not top else ""))
    p.append(f'<h2>{L(lang, "De dónde salen los datos", "Where the data comes from")}</h2><ul>' + "".join(f"<li>{t}</li>" for t in (
        L(lang, f'Versiones, fechas y archivos: <a href="{REPO}/releases" rel="noopener">publicaciones oficiales de PowerShell</a>. La página se revisa sola cada día.', f'Versions, dates and files: <a href="{REPO}/releases" rel="noopener">official PowerShell releases</a>. This page checks itself every day.'),
        L(lang, 'Soporte: <a href="https://learn.microsoft.com/en-us/powershell/scripting/install/powershell-support-lifecycle" rel="noopener">ciclo de vida de PowerShell</a>. Opciones del MSI: <a href="https://learn.microsoft.com/en-us/powershell/scripting/install/install-powershell-on-windows" rel="noopener">instalación en Windows</a>.', 'Support: <a href="https://learn.microsoft.com/en-us/powershell/scripting/install/powershell-support-lifecycle" rel="noopener">PowerShell lifecycle</a>. MSI options: <a href="https://learn.microsoft.com/en-us/powershell/scripting/install/install-powershell-on-windows" rel="noopener">install on Windows</a>.'),
        L(lang, 'Probamos la descarga, el SHA-256 y la instalación silenciosa de la 7.6.11 en Windows Server 2022 y 2025, el 30 de diciembre de 2026.', 'We tested the download, the SHA-256 and the silent install of 7.6.11 on Windows Server 2022 and 2025, on 30 December 2026.'))) + "</ul>")
    p.append(f'<h2>{L(lang, "También te puede servir", "You may also need")}</h2><div class="start-grid">' + "".join(f'<a class="start-card" href="{u}"><strong>{a}</strong><span>{b}</span></a>' for u, a, b in (
        (guide, L(lang, "Migrar a PowerShell 7.6", "Move to PowerShell 7.6"), L(lang, "Inventario, pruebas y despliegue por fases.", "Inventory, tests and a phased rollout.")),
        (L(lang, "/es/comprobador-versiones/", "/en/version-checker/"), L(lang, "Comprobador de versiones", "Version checker"), L(lang, "Pega tu lista y mira qué caduca.", "Paste your list and see what expires.")),
        (L(lang, "/es/parches-windows-server/", "/en/windows-server-patches/"), L(lang, "Parches de Windows Server", "Windows Server patches"), L(lang, "Qué instalar este mes en cada versión.", "What to install this month on each version.")))) + "</div>")
    changed = max(START, max(x["date"] for x in data["versions"]))
    return k.wrap(lang, DST, {
        "title": L(lang, f"PowerShell {v}: última versión 7.6 LTS y MSI", f"PowerShell {v}: latest 7.6 LTS version and MSI"),
        "h1": L(lang, f"PowerShell 7.6 LTS: última versión ({v}) e historial", f"PowerShell 7.6 LTS: latest version ({v}) and history"),
        "crumb": L(lang, "Versiones de PowerShell 7.6", "PowerShell 7.6 versions"), "kicker": "PowerShell",
        "desc": L(lang, f"PowerShell {v} es la última 7.6 LTS. Instalador MSI x64 y Arm64, SHA-256, fecha y cambios de cada versión 7.6, y si conviene pasar a la 7.7.", f"PowerShell {v} is the latest 7.6 LTS. MSI installer for x64 and Arm64, SHA-256, date and changes of every 7.6 version, and whether to move to 7.7."),
        "deck": L(lang, "Qué versión toca, su instalador oficial con el código para comprobarlo y qué cambió en cada una.", "Which version to use, its official installer with the hash to check it, and what changed in each one.")}, "\n".join(p), changed), changed


def build():
    data = json.loads(DATA.read_text("utf-8"))
    sitemap = (ROOT / "sitemap.xml").read_text("utf-8")
    out = {}
    for lang in DST:
        out[f"{DST[lang]}/index.html"], changed = page(data, lang)
        url = f"https://consolaabierta.com/{DST[lang]}/"
        if f"<loc>{url}</loc>" not in sitemap:
            links = "".join(f'<xhtml:link rel="alternate" hreflang="{h}" href="https://consolaabierta.com/{DST[l]}/"/>' for h, l in (("es", "es"), ("en", "en"), ("x-default", "es")))
            sitemap = sitemap.replace("</urlset>", f" <url><loc>{url}</loc><lastmod>{changed}</lastmod>{links}</url>\n</urlset>")
        sitemap = re.sub(rf"(<loc>{re.escape(url)}</loc><lastmod>)[^<]*", rf"\g<1>{changed}", sitemap)
    return {**out, "sitemap.xml": sitemap}


if __name__ == "__main__":
    if "--check" in sys.argv[1:]:
        stale = [f for f, t in build().items() if not (ROOT / f).exists() or (ROOT / f).read_text("utf-8") != t]
        sys.exit("Outdated, run build-powershell.py: " + ", ".join(stale)) if stale else print("POWERSHELL PAGES ARE CURRENT")
    else:
        refresh()
        for f, t in build().items():
            (ROOT / f).parent.mkdir(parents=True, exist_ok=True)
            (ROOT / f).write_text(t, "utf-8")
            print("Built", f)
