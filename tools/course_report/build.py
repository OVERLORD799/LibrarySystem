"""Build, export and inspect the course report. Run on Windows in a new output folder."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess

import pdfplumber

from diagrams import generate
from layout import Report, TITLE
from report import write
from schema import SCHEMA

ROOT = Path(__file__).resolve().parents[2]
SOURCES = ROOT / "tools/course_report"
SCREENS = "login admin books readers catalog current admin_loans book_categories reader_categories edit_book copies history reader".split()


def digest(filename):
    return sha256(filename.read_bytes()).hexdigest()


def read_team(path):
    if not path:
        return {"class": "〔待补充〕", "date": "〔报告日期待补充〕", "incomplete": True, "members": [
            {"name": "〔待补充〕", "id": "〔待补充〕", "work": "〔按实际分工补充〕", "rank": "〔待补充〕"}
        ]}
    if path.resolve().is_relative_to(ROOT) and not path.resolve().is_relative_to(ROOT / "build"):
        raise ValueError("Personal data must live outside tracked source folders")
    obj = json.loads(path.read_text(encoding="utf-8-sig"))
    if set(obj) == {"class_name", "name", "student_id", "date"}:
        obj = {"class": obj["class_name"], "date": obj["date"], "members": [
            {"name": obj["name"], "id": obj["student_id"], "rank": "第 1 名",
             "work": "课程需求分析与系统设计、数据库建模与实现、客户端和服务端开发、测试与报告撰写"}
        ]}
    if set(obj) != {"class", "date", "members"} or not 1 <= len(obj["members"]) <= 3:
        raise ValueError("Expected class, date and 1–3 members")
    for m in obj["members"]:
        if set(m) != {"name", "id", "work", "rank"}:
            raise ValueError("Each member needs name, id, work and rank")
    if not all(isinstance(v, str) and v.strip() and "[[" not in v and "待补充" not in v for v in (
        obj["class"], obj["date"], *(v for m in obj["members"] for v in m.values())
    )):
        raise ValueError("Supply the actual confirmed values as strings")
    return obj


def data_from_database(folder):
    metadata = json.loads((folder / "schema.json").read_text(encoding="utf-8-sig"))
    records = sorted(metadata["columns"], key=lambda col: (col["table"], col["ordinal"]))
    if len(records) != 38:
        raise ValueError("Expected 38 columns")
    for table, rows in SCHEMA.items():
        actual = [col for col in records if col["table"] == table]
        for ordinal, ((name, dtype, nullable, default, _), col) in enumerate(zip(rows, actual, strict=True), 1):
            facts = (col["schema"], col["ordinal"], col["column"], col["sqlType"], col["nullable"], col["identity"])
            expected = ("dbo", ordinal, name, dtype, nullable == "是", default == "自增")
            if facts != expected:
                raise ValueError((table, facts, expected))
            if col["identity"] and (col["identitySeed"], col["identityIncrement"]) != (1, 1):
                raise ValueError(f"{table}: IDENTITY values")
            wanted = "" if default in ("无", "自增", "系统生成") else default
            canonical = lambda val: re.sub(r"[()\s]", "", val or "").upper()
            if canonical(wanted) != canonical(col["default"]):
                raise ValueError(f"{table}.{name}: DEFAULT")
    for key, size in {"indexes": 20, "foreignKeys": 6, "checks": 15, "defaults": 5, "views": 1, "triggers": 1}.items():
        if len(metadata[key]) != size:
            raise ValueError(f"Unexpected {key}")
    if (any(fk["deleteAction"] != "NO_ACTION" or fk["disabled"] or fk["notTrusted"] for fk in metadata["foreignKeys"]) or
            any(c["disabled"] or c["notTrusted"] for c in metadata["checks"]) or
            any(i["disabled"] for i in metadata["indexes"])):
        raise ValueError("Unexpected constraints / index state")
    if metadata["views"][0]["name"] != "BookInventory" or metadata["triggers"][0]["name"] != "TR_Loans_PreserveHistory":
        raise ValueError("Expected inventory view and history trigger")
    line = next(s for s in (folder / "install.txt").read_text(encoding="utf-8-sig").splitlines()
                if "consistency PASS [LibrarySystem]" in s)
    raw = {key: int(num) for key, num in re.findall(r"([A-Za-z]+)=(\d+)", line)}
    counts = {key: raw[key] for key in SCHEMA}
    status = [raw[v] for v in ("Borrowed", "Returned", "Cancelled")]
    if min(counts.values()) < 3 or sum(status) != counts["Loans"] or raw["Available"] + status[0] != counts["BookCopies"]:
        raise ValueError("Counts inconsistent")
    backup = (folder / "backup.txt").read_text(encoding="utf-8-sig")
    restore = (folder / "restore.txt").read_text(encoding="utf-8-sig")
    if not all(v in backup for v in ("BackupType=1 FULL Position=1 COPY_ONLY CHECKSUM",
                                     "RESTORE VERIFYONLY WITH CHECKSUM PASS", "compatibility=160")):
        raise ValueError("Backup evidence incomplete")
    if not all(v in restore for v in ("RESTORE DATABASE", "WITH MOVE, CHECKSUM, RECOVERY PASS",
                                      "DBCC CHECKDB PASS", "Schema definitions match:",
                                      *(f"Source/restored comparison PASS {table}" for table in SCHEMA))):
        raise ValueError("Restoration evidence incomplete")
    log = (folder / "service.txt").read_text(encoding="utf-8-sig")
    details = re.findall(r"HTTP \+ SQL PASS loan=(\d+) copy=(\d+) status=([A-Z]+) available=(\d+)/(\d+) term=(\d+) days", log)
    if details != [("14", "1", "BORROWED", "2", "3", "30"), ("14", "1", "RETURNED", "3", "3", "30"),
                   ("15", "1", "BORROWED", "2", "3", "30"), ("15", "1", "CANCELLED", "3", "3", "30")]:
        raise ValueError("Revisit demonstration sequence before writing the analysis")
    for token in ("quota refusal 409", "no-available-copy 409", "role isolation 403", "duplicate return rejected",
                  "PASS restart, admin historical query, 15 loans, 50 available", "book creation/update/read/delete"):
        if token not in log:
            raise ValueError(f"Missing application evidence: {token}")
    return {"counts": counts, "status": status, "cycle": details}


def page_text(pdf):
    with pdfplumber.open(pdf) as file:
        texts = [page.extract_text() or "" for page in file.pages]
        markers = ["".join(c["text"] for c in page.chars if "SimHei" in c["fontname"]) for page in file.pages]
        return texts, markers


def mapping(pages, outline):
    result = {}
    for _, _, title, key in outline:
        matches = [i for i, page in enumerate(pages, 1) if i >= 3 and title.replace(" ", "") in re.sub(r"\s", "", page)]
        if not matches:
            raise ValueError(f"Heading missing: {title}")
        result[key] = matches[0]
    return result


def render(out, screens, db, team, inspection=False):
    if not inspection:
        reviewed_db_path = db / "screenshots.txt"
        if "Schema definitions match:" not in reviewed_db_path.read_text(encoding="utf-8-sig"):
            raise ValueError("Screenshot database has no schema evidence")
        if screens.resolve() == ROOT / "docs/06_testing/evidence/swarm/gui":
            raise ValueError("Historical test screens can only be used for layout inspections")
    out.mkdir(parents=True, exist_ok=False)
    art = out / "art"
    generate(art)
    data = data_from_database(db)
    pages = {}
    for pass_no in range(1, 4):
        target = out / ("first" if pass_no == 1 else f"pass{pass_no}")
        target.mkdir()
        docx = target / (TITLE + ".docx")
        pdf = docx.with_suffix(".pdf")
        doc = Report(screens, art, pages)
        write(doc, team, data)
        doc.save(docx)
        subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File",
                        str(SOURCES / "export.ps1"), "-InputFile", str(docx)], check=True, timeout=180)
        texts, markers = page_text(pdf)
        print(f"Pass {pass_no} pages={len(texts)} figures={len(doc.figures)} tables={len(doc.tables)}", flush=True)
        # Keep extracted pages in memory. Group information belongs only in local report files.
        fresh = mapping(markers, doc.outline)
        if pages == fresh or inspection:
            break
        pages = fresh
    else:
        raise RuntimeError("Unstable TOC")
    meta = {"report": TITLE, "pages": len(texts), "toc": fresh, "outline": doc.outline, "figures": doc.figures,
            "tables": doc.tables, "data": data, "metadata_sha256": digest(db / "schema.json"),
            "screens": {s: digest(screens / f"{s}.png") for s in SCREENS},
            "docx_sha256": digest(docx), "pdf_sha256": digest(pdf), "inspection": inspection,
            "team_missing": bool(team.get("incomplete"))}
    (target / "manifest.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Outputs in {target.name}", flush=True)


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--screens", type=Path, required=True)
    args.add_argument("--db", type=Path, default=ROOT / "docs/06_testing/evidence/r5/database")
    args.add_argument("--out", type=Path, required=True)
    args.add_argument("--team", type=Path)
    args.add_argument("--inspection", action="store_true", help="First-pass page trace only, before TOC update")
    options = args.parse_args()
    if not options.out.resolve().is_relative_to(ROOT / "build"):
        raise ValueError("Use an ignored build subdirectory")
    render(options.out, options.screens, options.db, read_team(options.team), options.inspection)
