#!/usr/bin/env python3
"""Build the eight LLM Engineering lab ZIPs from labs/llm-engineering.

Output is deterministic: sorted entries, forward slashes, fixed timestamps and
files at the archive root, so `cd <folder>; .\\run.ps1` works as documented.
Use --check to verify that the committed ZIPs match their sources.
"""
import io
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LABS = {
    "01-transformer-internals": "transformer-internals/transformer-internals-01-lab.zip",
    "02-self-attention": "self-attention/self-attention-02-lab.zip",
    "03-training-optimisation": "training/training-optimisation-03-lab.zip",
    "04-inference-engineering": "inference/inference-engineering-04-lab.zip",
    "05-llm-serving": "serving/llm-serving-05-lab.zip",
    "06-quantization": "quantization/llm-quantization-06-lab.zip",
    "07-distributed-inference": "distributed-inference/llm-distributed-inference-07-lab.zip",
    "08-benchmarking": "benchmarking/llm-benchmarking-08-lab.zip",
}


def sources(lab):
    base = ROOT / "labs" / "llm-engineering" / lab
    files = (p for p in base.rglob("*") if p.is_file() and "__pycache__" not in p.parts)
    return {p.relative_to(base).as_posix(): p.read_bytes() for p in sorted(files)}


def build(files):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name, data in sorted(files.items()):
            info = zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            archive.writestr(info, data)
    return buffer.getvalue()


def main():
    check = "--check" in sys.argv[1:]
    stale = []
    for lab, target in LABS.items():
        files, path = sources(lab), ROOT / "assets" / "labs" / target
        if check:
            with zipfile.ZipFile(path) as archive:
                packed = {i.filename: archive.read(i) for i in archive.infolist() if not i.is_dir()}
            if packed != files:
                stale.append(target)
        else:
            path.write_bytes(build(files))
            print(f"Built {target}")
    if stale:
        sys.exit("Outdated lab ZIPs, run build-llm-labs.py: " + ", ".join(stale))
    if check:
        print("ALL LLM LAB ZIPS MATCH THEIR SOURCES")


if __name__ == "__main__":
    main()
