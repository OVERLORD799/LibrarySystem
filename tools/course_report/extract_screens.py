"""Recover only the 13 previously audited screen captures, without regenerating the images."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile

from build import SCREENS, ROOT


def extract(docx, out):
    if not out.resolve().is_relative_to(ROOT / "build"):
        raise ValueError("Use an ignored build subdirectory")
    audit = ROOT / "docs/06_testing/evidence/r5/report/report_audit.json"
    expected = json.loads(audit.read_text(encoding="utf-8"))["screens_sha256"]
    if set(expected) != set(SCREENS):
        raise ValueError("Capture manifest differs")
    with ZipFile(docx) as src:
        embedded = {sha256(data).hexdigest(): data for n in src.namelist() if n.startswith("word/media/")
                    and n.lower().endswith(".png") for data in [src.read(n)]}
    if not set(expected.values()) <= set(embedded):
        raise ValueError("One or more original captures are missing")
    out.mkdir(parents=True, exist_ok=False)
    for name in SCREENS:
        with (out / f"{name}.png").open("xb") as f:
            f.write(embedded[expected[name]])
    print(f"Verified {len(SCREENS)} original PNG captures")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("docx", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    extract(args.docx, args.out)
