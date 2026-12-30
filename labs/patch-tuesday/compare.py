#!/usr/bin/env python3
"""Turn the raw output of a machine into a small result with a verdict. The rules are fixed and are the ones on the page.

  python3 compare.py raw/2022.json results/          writes results/2026-12-2022.json

bad   the update does not install, or something that worked stops working. It is published only when two runs agree
look  everything works, but a setting, a port, a service or an answer changes, a new error appears, or it cannot be removed
ok    none of that

Before the update the tests run twice, with a restart in between. What changes there, changes by itself and does not count.
A change counts as the update's only if it goes back when the update is removed. The rest is listed apart.
"""
import json
import re
import sys
from pathlib import Path

IGNORE = re.compile(r"SecureBoot\\Servicing\\")  # what a Windows task writes about its own last run
LABELS = ("services", "ports", "features", "smb", "tls", "security", "audit", "firewall", "tasks")


def split(items):
    """'name = value' lines as a dictionary; the rest, as they are."""
    out = {}
    for x in items or []:
        name, sep, value = x.partition(" = ")
        out[name] = value if sep else ""
    return out


def changes(a, b):
    a, b = split(a), split(b)
    return ([{"what": k, "now": b[k]} for k in b if k not in a] + [{"what": k, "was": a[k], "now": b[k]} for k in b if k in a and a[k] != b[k]] + [{"what": k, "was": a[k], "gone": True} for k in a if k not in b])


def compare(raw):
    stages = raw["stages"]
    done = {"server": raw["server"], "kb": raw["to"][2], "to": f"{raw['build']}.{raw['to'][0]}", "from_kb": raw["from"][2], "from": f"{raw['build']}.{raw['from'][0]}", "released": raw["to"][1], "tested": raw["date"], "title": raw.get("title", ""), "mb": sum(f["mb"] for f in raw.get("files", []))}
    if "after" not in stages:
        if "before" not in stages:
            sys.exit("Without the tests before the update there is nothing to say: " + raw.get("error", ""))
        if not raw.get("error", "").startswith("install KB"):
            sys.exit("The lab failed, not the update: " + raw.get("error", ""))
        return {**done, "verdict": "bad", "failed_to_install": True, "error": raw.get("error", "")[:300]}
    before, after, removed = stages["before"], stages["after"], stages.get("removed")
    tests = lambda s: {t["name"]: t for t in s["tests"]}
    for stage in stages.values():  # PowerShell 5.1 writes some strings as objects, and leaves gaps
        stage["state"] = {k: [y for x in (v if isinstance(v, list) else [v]) if isinstance(y := x.get("value") if isinstance(x, dict) else x, str) and y] for k, v in stage["state"].items()}
    a, b, c = tests(before), tests(after), tests(removed) if removed else {}
    done.update(attempts=raw.get("attempts", 1), resets=[x for x in raw.get("resets", []) if raw["to"][2] in x], install=raw.get("install"), remove=raw.get("remove") if removed else None, tests=len(b), passed=sum(t["ok"] for t in b.values()),
                broken=[{"test": n, "says": b[n]["value"][:300], "back": c.get(n, {}).get("ok")} for n in b if n in a and a[n]["ok"] and not b[n]["ok"]],
                already=[n for n in b if n in a and not a[n]["ok"] and not b[n]["ok"]], repaired=[n for n in b if n in a and not a[n]["ok"] and b[n]["ok"]],
                answers=[{"test": n, "was": a[n]["value"][:200], "now": b[n]["value"][:200]} for n in b if n in a and a[n]["ok"] and b[n]["ok"] and a[n]["value"] != b[n]["value"]])
    s0, s1 = before["state"], after["state"]
    first = stages.get("first")
    alone = {(k, x["what"]) for k in LABELS for x in changes(first["state"].get(k), s0.get(k))} if first else set()
    shaky = {n for n, t in tests(first).items() if n in a and (t["ok"], t["value"]) != (a[n]["ok"], a[n]["value"])} if first else set()
    done["settings"], done["stayed"] = {}, {}
    for area in LABELS:
        found = [x for x in changes(s0.get(area), s1.get(area)) if not IGNORE.search(x["what"]) and (area, x["what"]) not in alone]
        still = {x["what"] for x in changes(s0.get(area), removed["state"].get(area))} if removed else set()
        for key, some in (("settings", [x for x in found if x["what"] not in still]), ("stayed", [x for x in found if x["what"] in still])):
            if some:
                done[key][area] = some
    done["answers"] = [x for x in done["answers"] if x["test"] not in shaky]
    done["files"] = len(set(s1["files"]) - set(s0["files"]))
    done["policies"] = len(set(s1["policies"]) - set(s0["policies"]))
    kind = lambda x: x.split(":")[0]
    known = {kind(x) for x in s0["errors"]} | ({kind(x) for x in first["state"]["errors"]} if first else set()) | ({kind(x) for x in removed["state"]["errors"]} if removed else set())
    done["errors"] = [x[:260] for x in s1["errors"] if kind(x) not in known]
    done["used_gb"] = [before["usedGB"], after["usedGB"]]
    done["verdict"] = "bad" if done["broken"] else "look" if done["answers"] or done["settings"] or done["errors"] or not removed else "ok"
    return done


if __name__ == "__main__":
    folder = Path(sys.argv[-1])
    folder.mkdir(parents=True, exist_ok=True)
    results = [compare(json.loads(Path(f).read_text())) for f in sys.argv[1:-1]]
    result = results[0]
    if result["verdict"] == "bad":
        # Bad news needs a second run that says the same.
        if len(results) < 2:
            sys.exit(3)
        again = results[1]
        same = [x for x in result["broken"] if x["test"] in {y["test"] for y in again["broken"]}]
        if again["verdict"] != "bad" or not (same or (result.get("failed_to_install") and again.get("failed_to_install"))):
            result = again if again["verdict"] != "bad" else sys.exit("Two runs, two different failures: look at it by hand")
        else:
            result["broken"], result["runs"] = same or result.get("broken", []), 2
    name = folder / f"{result['released'][:7]}-{result['server']}-{result['kb'].lower()}.json"
    name.write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n")
    print(name, result["verdict"])
