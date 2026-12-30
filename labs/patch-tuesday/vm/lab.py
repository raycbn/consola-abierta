#!/usr/bin/env python3
"""Boot a throwaway Windows Server, install last month's update, set up a small domain, install this month's
update, and run the same tests before, after and once it is removed. Everything is deleted with the runner.

  sudo python3 lab.py 2022 out.json        needs /dev/kvm, qemu, ntfs-3g and about 60 GB of disk
"""
import datetime
import http.server
import json
import os
import re
import secrets
import string
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
WORK = Path(os.environ.get("RUNNER_TEMP", "/tmp")) / "lab"
# Microsoft's evaluation lasts 180 days. The first copy started on 30 December 2026, and this lab does not renew it.
LAST_DAY = datetime.date(2027, 6, 27)
IMAGES = {"2016": (2195174, "iso", 14393), "2019": (2195334, "vhd", 17763), "2022": (2195166, "vhd", 20348), "2025": (2293215, "vhdx", 26100)}
AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) ConsolaAbiertaLab"
START = time.time()


def say(*a):
    print(f"[{int(time.time() - START) // 60:3d} min]", *a, flush=True)


def sh(*a, **k):
    return subprocess.run(a, check=True, text=True, **k)


def fetch(url, target=None, data=None):
    request = urllib.request.Request(url, data, {"User-Agent": AGENT})
    for turn in range(5):
        try:
            with urllib.request.urlopen(request, timeout=120) as r:
                if target is None:
                    return r.read().decode("utf-8", "replace")
                with open(target, "wb") as f:
                    while chunk := r.read(1 << 22):
                        f.write(chunk)
                return target
        except OSError as error:
            say("retry", url[:90], error)
            time.sleep(10 * (turn + 1))
    sys.exit("Could not download " + url)


def catalog(kb, build):
    """Files of one update in the Microsoft Update Catalog, for the x64 server of that build."""
    page = fetch(f"https://www.catalog.update.microsoft.com/Search.aspx?q={urllib.parse.quote(kb)}")
    rows = re.findall(r"id=[\"']([0-9a-f-]{36})_link[\"'][^>]*>\s*(.*?)\s*</a>", page, re.S)
    name = {14393: "Server 2016", 17763: "Server 2019", 20348: "21H2", 26100: "24H2"}[build]
    rows = [(i, re.sub(r"\s+", " ", t)) for i, t in rows if "x64" in t and "Dynamic" not in t]
    pick = [r for r in rows if name in r[1] and "erver" in r[1]] or [r for r in rows if "erver" in r[1]]
    if not pick:
        sys.exit(f"{kb}: not found in the catalog: {rows or re.sub("<[^>]+>|[ \\n\\r\\t]+", " ", page)[:600]}")
    if " " in kb:  # a search by words: the newest one
        pick = sorted((r for r in pick if "Servicing Stack" in r[1]), key=lambda r: r[1], reverse=True)
        kb = re.search(r"KB\d+", pick[0][1])[0]
    say("catalog", kb, pick[0][1])
    body = urllib.parse.urlencode({"updateIDs": json.dumps([{"size": 0, "languages": "", "uidInfo": pick[0][0], "updateID": pick[0][0]}])}).encode()
    links = re.findall(r"url = '([^']+)'", fetch("https://www.catalog.update.microsoft.com/DownloadDialog.aspx", data=body))
    folder = WORK / "www" / kb
    folder.mkdir(parents=True, exist_ok=True)
    files = []
    for link in links:
        f = folder / link.rsplit("/", 1)[1]
        fetch(link, f)
        files.append({"name": f.name, "mb": round(f.stat().st_size / 1048576)})
    say("files", files)
    return pick[0][1], files, kb


class Machine:
    """The virtual machine and the queue of scripts that its agent collects."""

    def __init__(self, version):
        self.version, self.job, self.result, self.boot, self.lock = version, None, None, None, threading.Condition()
        self.password = "".join(secrets.choice(string.ascii_letters + string.digits) for _ in range(20)) + "aA1!"
        print(f"::add-mask::{self.password}")
        machine = self

        class Handler(http.server.SimpleHTTPRequestHandler):
            def __init__(self, *a):
                super().__init__(*a, directory=str(WORK / "www"))

            def log_message(self, *a):
                pass

            def do_GET(self):
                if not self.path.startswith("/next"):
                    return super().do_GET()
                with machine.lock:
                    machine.boot = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)["boot"][0]
                    machine.lock.notify_all()
                    if not machine.job or machine.job[2] == machine.boot:
                        self.send_response(204)
                        return self.end_headers()
                    number, script, _ = machine.job
                    machine.job, machine.taken = (number, script, machine.boot), machine.boot
                self.send_response(200)
                self.send_header("X-Job", str(number))
                self.send_header("Content-Length", str(len(script)))
                self.end_headers()
                self.wfile.write(script)

            def do_POST(self):
                q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
                body = self.rfile.read(int(self.headers["Content-Length"])).decode("utf-8", "replace")
                with machine.lock:
                    if machine.job and int(q["id"][0]) == machine.job[0]:
                        machine.result, machine.job = (int(q["code"][0]), body), None
                        machine.lock.notify_all()
                self.send_response(200)
                self.send_header("Content-Length", "0")
                self.end_headers()

        self.number, self.resets = 0, []
        (WORK / "www").mkdir(parents=True, exist_ok=True)
        threading.Thread(target=http.server.ThreadingHTTPServer(("127.0.0.1", 8000), Handler).serve_forever, daemon=True).start()

    def start(self, disk, uefi, extra=()):
        firmware = []
        if uefi:
            sh("cp", "/usr/share/OVMF/OVMF_VARS_4M.fd", str(WORK / "vars.fd"))
            firmware = ["-drive", "if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd", "-drive", f"if=pflash,format=raw,file={WORK}/vars.fd"]
        self.process = subprocess.Popen([
            "qemu-system-x86_64", "-enable-kvm", "-machine", "q35", "-cpu", "host,hv_relaxed,hv_spinlocks=0x1fff,hv_vapic,hv_time" + (",hv_vpindex,hv_synic,hv_stimer" if uefi else ""), "-smp", "4", "-m", "10240",
            "-drive", f"file={disk},if=none,id=d,cache=unsafe,discard=unmap", "-device", "ide-hd,drive=d,bus=ide.0,bootindex=1", "-netdev", "user,id=n", "-device", "e1000e,netdev=n",
            "-rtc", "base=utc", "-display", "none", "-vga", "std", "-monitor", f"unix:{WORK}/monitor,server,nowait", *firmware, *extra])

    def picture(self, name):
        """A screenshot, to see why a machine does not answer."""
        ppm = WORK / f"{name}.ppm"
        # A key first: the screen goes dark after some minutes.
        subprocess.run(["socat", "-t3", "-", f"unix-connect:{WORK}/monitor"], input="sendkey shift\n", text=True, capture_output=True, timeout=20)
        time.sleep(3)
        subprocess.run(["socat", "-t3", "-", f"unix-connect:{WORK}/monitor"], input=f"screendump {ppm}\n", text=True, capture_output=True, timeout=20)
        time.sleep(2)
        subprocess.run(["convert", str(ppm), str(WORK / f"{name}.png")])

    def wait(self, done, minutes, what):
        limit = time.time() + minutes * 60
        with self.lock:
            while not done():
                if time.time() > limit or self.process.poll() is not None:
                    self.picture("stuck")
                    raise RuntimeError(f"No answer: {what}")
                self.lock.wait(5)

    def run(self, script, minutes=20, what="job", reboot=False, **values):
        """Run a script and return its text. With reboot, wait until the machine is back."""
        text = script.read_text("utf-8-sig") if isinstance(script, Path) else script
        for k, v in values.items():
            text = text.replace(f"@@{k}@@", str(v))
        began = time.time()
        with self.lock:
            self.number += 1
            self.result = None
            self.job = (self.number, text.encode(), None)
        self.wait(lambda: self.result is not None, minutes, what)
        code, out = self.result
        worked = time.time()
        if reboot:
            if code != 3010:
                raise RuntimeError(f"{what}: code {code}: {out[:200]} … {out[-1200:]}")
            # These machines sometimes stop at the Windows logo, with or without an update. Press reset, and count it.
            # An update can take its time to finish, so it gets longer.
            waits = [25, 12, 12, 12] if what.startswith(("install", "remove")) else [8] * 7
            while True:
                try:
                    self.wait(lambda: self.boot != self.taken, waits.pop(0), what + ": restart")
                    break
                except RuntimeError:
                    if not waits or self.process.poll() is not None:
                        raise
                    say("reset:", what)
                    self.resets.append(what)
                    subprocess.run(["socat", "-t3", "-", f"unix-connect:{WORK}/monitor"], input="system_reset\n", text=True, capture_output=True, timeout=20)
        say(what, f"code {code}", f"{round(worked - began)} s", f"+ {round(time.time() - worked)} s restart" if reboot else "")
        self.times = (round((worked - began) / 60, 1), round((time.time() - worked) / 60, 1))
        return out


def prepare(version, machine):
    link, kind, _ = IMAGES[version]
    image, disk = WORK / f"image.{kind}", WORK / "disk.qcow2"
    fetch(f"https://go.microsoft.com/fwlink/p/?linkid={link}&clcid=0x409&culture=en-us&country=us", image)
    say("image", round(image.stat().st_size / 1e9, 1), "GB")
    answers = (HERE / "unattend.xml").read_text().replace("@@PASS@@", machine.password)
    if kind == "iso":
        sh("qemu-img", "create", "-q", "-f", "qcow2", str(disk), "50G")
        letter = "".join(f'<RunSynchronousCommand wcm:action="add"><Order>{n}</Order><Path>{p}</Path></RunSynchronousCommand>' for n, p in ((1, "cmd.exe /c mkdir C:\\lab"), (2, "cmd.exe /c copy A:\\agent.ps1 C:\\lab"), (3, "cmd.exe /c copy A:\\setup.cmd C:\\lab")))
        pe = (HERE / "winpe.xml").read_text()
        floppy = WORK / "floppy.img"
        sh("mkfs.vfat", "-C", str(floppy), "1440", stdout=subprocess.DEVNULL)
        (WORK / "autounattend.xml").write_text(answers.replace("@@PE@@", pe).replace("@@COPY@@", letter))
        sh("mcopy", "-i", str(floppy), str(WORK / "autounattend.xml"), str(HERE / "agent.ps1"), str(HERE / "setup.cmd"), "::")
        machine.start(disk, False, ["-drive", f"file={floppy},if=floppy,format=raw", "-drive", f"file={image},if=none,id=cd,media=cdrom,readonly=on", "-device", "ide-cd,drive=cd,bus=ide.1,bootindex=2"])
        return
    sh("qemu-img", "create", "-q", "-f", "qcow2", "-F", "vpc" if kind == "vhd" else kind, "-b", str(image), str(disk))
    sh("modprobe", "nbd", "max_part=8")
    sh("qemu-nbd", "-c", "/dev/nbd0", str(disk))
    time.sleep(3)
    mount = WORK / "mount"
    mount.mkdir(exist_ok=True)
    sh("ntfs-3g", "/dev/nbd0p3" if kind == "vhdx" else "/dev/nbd0p1", str(mount))
    (mount / "Windows/Panther").mkdir(exist_ok=True)
    (mount / "Windows/Panther/unattend.xml").write_text(answers.replace("@@PE@@", "").replace("@@COPY@@", ""))
    (mount / "lab").mkdir(exist_ok=True)
    for f in ("agent.ps1", "setup.cmd"):
        (mount / "lab" / f).write_bytes((HERE / f).read_bytes())
    sh("umount", str(mount))
    sh("qemu-nbd", "-d", "/dev/nbd0", stdout=subprocess.DEVNULL)
    machine.start(disk, kind == "vhdx")


def autopsy(version, out):
    """After a failure: what the machine wrote on its own disk."""
    _, kind, _ = IMAGES[version]
    subprocess.run(["modprobe", "nbd", "max_part=8"])
    subprocess.run(["qemu-nbd", "--read-only", "-c", "/dev/nbd0", str(WORK / "disk.qcow2")])
    time.sleep(3)
    mount = WORK / "mount"
    mount.mkdir(exist_ok=True)
    subprocess.run(["mount", "-t", "ntfs-3g", "-o", "ro", "/dev/nbd0p3" if kind == "vhdx" else "/dev/nbd0p1", str(mount)])
    for name in ("lab/setup.txt", "lab/agent.log", "Windows/Panther/UnattendGC/setuperr.log"):
        f = mount / name
        if f.exists():
            raw = f.read_bytes()[-9000:]
            print(f"--- {name}\n" + raw.decode("utf-16" if raw[:2] == b"\xff\xfe" else "utf-8", "replace")[-5000:], flush=True)
    print([x.name for x in (mount / "lab").glob("*")], flush=True)
    subprocess.run(["umount", str(mount)])
    subprocess.run(["qemu-nbd", "-d", "/dev/nbd0"])


def choose(version):
    """This month's update, and the last one of an earlier month."""
    build = IMAGES[version][2]
    releases = next(x["releases"] for x in json.loads((ROOT / "assets/data/exposure.json").read_text())["servers"].values() if x["build"] == build)
    good = [r for r in releases if r[2] and r[3]]  # with fixes: leaves out previews
    new = good[-1]
    old = [r for r in good if r[1][:7] < new[1][:7]][-1]
    return build, old, new


def plan():
    """The servers whose newest update has no result yet, as a list for GitHub Actions."""
    if datetime.date.today() > LAST_DAY:
        return []
    done = {json.loads(f.read_text())["kb"] for f in (HERE.parent / "results").glob("*.json")}
    return [v for v in IMAGES if choose(v)[2][2] not in done]


def main():
    if sys.argv[1] == "plan":
        return print(json.dumps(plan()))
    version, out = sys.argv[1], Path(sys.argv[2])
    if datetime.date.today() > LAST_DAY:
        sys.exit("The evaluation period of this lab has ended. See labs/patch-tuesday/README.md")
    WORK.mkdir(parents=True, exist_ok=True)
    build, old, new = choose(version)
    say(version, "from", old[:3], "to", new[:3])
    report = {"server": version, "build": build, "from": old[:3], "to": new[:3], "date": datetime.date.today().isoformat(), "stages": {}}
    machine = Machine(version)
    try:
        titles = {r[2]: catalog(r[2], build) for r in (old, new)}
        report["title"], report["files"], _ = titles[new[2]]
        # Evaluation copies are old: Microsoft asks for a newer servicing stack first.
        first = {"2016": "Servicing Stack Update Windows Server 2016 x64", "2019": "KB5005112"}.get(version)
        stack = catalog(first, build) if first else None
        prepare(version, machine)
        machine.wait(lambda: machine.boot, 20, "first start")
        say("first start done")
        tests = HERE / "tests.ps1"
        install = HERE / "install.ps1"
        def update(kb, build_number, files):
            """Install, and try once more after a failure, as an administrator would. Returns the attempts."""
            for attempt in (1, 2):
                try:
                    machine.run(install, 180, f"install {kb}", True, KB=kb, BUILD=build_number, FILES=",".join(f["name"] for f in files))
                    return attempt
                except RuntimeError as error:
                    if attempt == 2 or ": code " not in str(error):
                        raise
                    say("one more try in 5 minutes:", error)
                    time.sleep(300)

        if stack:
            update(stack[2], 0, stack[1])
        update(old[2], f"{build}.{old[0]}", titles[old[2]][1])
        machine.run(HERE / "roles.ps1", 40, "roles", True, PASS=machine.password)
        machine.run(HERE / "domain.ps1", 40, "domain", True, PASS=machine.password)
        machine.run(HERE / "services.ps1", 40, "services", True, PASS=machine.password)

        def stage(name):
            text = machine.run(tests, 40, f"tests {name}", PASS=machine.password)
            (out.parent / f"{version}-{name}.txt").write_text(text)
            report["stages"][name] = json.loads(text[text.index("<<<JSON") + 7:text.index("JSON>>>")])
            bad = [t["name"] for t in report["stages"][name]["tests"] if not t["ok"]]
            say(name, report["stages"][name]["build"], len(report["stages"][name]["tests"]), "tests, failed:", bad)

        # Twice, with a restart in between: what changes here, changes by itself.
        stage("first")
        machine.run("exit 3010", 20, "restart", True)
        stage("before")
        report["attempts"] = update(new[2], f"{build}.{new[0]}", titles[new[2]][1])
        report["install"] = {"minutes": machine.times[0], "restart": machine.times[1]}
        stage("after")
        machine.run(HERE / "remove.ps1", 120, f"remove {new[2]}", True, BUILD=f"{build}.{new[0]}")
        report["remove"] = {"minutes": machine.times[0], "restart": machine.times[1]}
        stage("removed")
    except (RuntimeError, ValueError) as error:
        report["error"] = str(error)[:1500]
        say("ERROR", error)
    finally:
        report["resets"] = machine.resets
        out.write_text(json.dumps(report, indent=1))
        if hasattr(machine, "process"):
            machine.process.kill()
            machine.process.wait()
        if "error" in report:
            autopsy(version, out)
    sys.exit(1 if "error" in report else 0)


main()
