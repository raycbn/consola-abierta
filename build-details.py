#!/usr/bin/env python3
"""Build assets/data/details.json: component, impact, severity and CVSS of each Windows Server flaw since July 2026.

Source: Microsoft Security Update Guide (CVRF), the same documents as build-exposure.py. The file remembers which
documents it has read, so a daily run only reads what changed. Use --check in CI: it validates without the network.
"""
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "assets/data/details.json"
API = "https://api.msrc.microsoft.com/cvrf/v3.0/"
SINCE = "2026-07"


def fetch(url):
    run = subprocess.run(["curl", "-fsSL", "-m", "300", "--retry", "4", "--retry-delay", "5", "-H", "Accept: application/json", url], capture_output=True)
    if run.returncode:
        sys.exit(f"{url}: {run.stderr.decode()[:200]}")
    return json.loads(run.stdout.decode("utf-8"))


def read(doc, cves):
    names = {p["ProductID"]: p["Value"] for p in doc["ProductTree"]["FullProductName"]}
    server = {p for p, n in names.items() if n.startswith("Windows Server")}
    for v in doc.get("Vulnerability", []):
        mine = {p for s in v.get("ProductStatuses", []) for p in s.get("ProductID", [])} & server
        if not mine:
            continue
        said = lambda kind: Counter((t.get("Description") or {}).get("Value") or "" for t in v.get("Threats", []) if t.get("Type") == kind and mine & set(t.get("ProductID") or [])).most_common(1)
        component = next((n["Title"] for n in v.get("Notes", []) if n.get("Type") == 7 and n.get("Title")), "")
        scores = [(s["BaseScore"], s["Vector"]) for s in v.get("CVSSScoreSets", []) if mine & set(s.get("ProductID") or [])]
        score, vector = max(scores, default=(0, ""))
        # Reachable over the network, without an account and without anyone clicking.
        remote = all(x in vector for x in ("AV:N", "PR:N", "UI:N"))
        cves[v["CVE"]] = [component, (said(0) or [("",)])[0][0], (said(3) or [("",)])[0][0], score, 1 if remote else 0]


def validate(data):
    assert len(data["cves"]) > 800, "too few flaws"
    known = sum(bool(v[0] and v[1]) for v in data["cves"].values())
    assert known > len(data["cves"]) * 0.9, f"only {known} of {len(data['cves'])} have component and impact"


if __name__ == "__main__":
    data = json.loads(OUT.read_text("utf-8")) if OUT.exists() else {"source": "https://msrc.microsoft.com/update-guide", "documents": {}, "cves": {}}
    if "--check" not in sys.argv[1:]:
        for doc in fetch(API + "updates")["value"]:
            if doc["InitialReleaseDate"] >= SINCE and data["documents"].get(doc["ID"]) != doc["CurrentReleaseDate"]:
                read(fetch(API + "cvrf/" + doc["ID"]), data["cves"])
                data["documents"][doc["ID"]] = doc["CurrentReleaseDate"]
                print("Read", doc["ID"], flush=True)
        validate(data)
        OUT.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":"), sort_keys=True) + "\n", "utf-8")
    validate(data)
    print("DETAILS ARE VALID", len(data["cves"]))
