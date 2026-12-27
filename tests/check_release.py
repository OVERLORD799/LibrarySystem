"""Cross-check the local R5 evidence. Never install, restore, extract or modify a candidate."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
from zipfile import ZipFile

from stage import MANIFEST, ROOT, Baseline

TEST = ROOT / "docs/06_testing"
EV = TEST / "evidence/r5"
QA = EV / "qa/named"
R5 = MANIFEST["stages"]["R5"]
LIMITS = R5["releaseChecks"]
NOTES = ROOT / "docs/07_delivery/release_manifest.md"
ARCHIVE_ROOT = "LibrarySystem_R5_Candidate/"


def read(path):
    return path.read_text(encoding="utf-8-sig")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def rows(text, identifier):
    return [[s.strip() for s in line.split("|")[1:-1]] for line in text.splitlines()
            if re.match(r"^\| " + identifier + r" \|", line)]


def cross_reference():
    original = TEST / "test_cases.md"
    pattern = r"[A-Z0-9]+-\d{2}"
    baseline = rows(Baseline("R4").read(original), pattern)
    current = rows(read(TEST / "release_cases.md"), pattern)
    require(baseline == rows(read(original), pattern), "R4 cases changed")
    require(len(baseline) == len(current) == len({r[0] for r in current}) == 80, "Case count or duplicates")
    changed = {"IT-03": "PASS", "DB-06": "PASS", "E2E-03": "PASS", "E2E-04": "PARTIAL"}
    for old, cur in zip(baseline, current):
        require(len(cur) == 6 and cur[:3] == [old[0], old[2], old[-1]] and all(cur), old[0])
        require(cur[3] == changed.get(old[0], old[-1]), old[0] + " decision")
        paths = re.findall(r"\]\(([^)]+)\)", cur[-1])
        require(paths and all((TEST / p).is_file() for p in paths), old[0] + " evidence")
    require(Counter(r[3] for r in current) == LIMITS["cases"], "Release outcome mismatch")
    checks = rows(read(TEST / "round5_verification.md"), r"AC-\d{2}")
    require([r[0] for r in checks] == [f"AC-{x:02}" for x in range(1, R5["acceptanceCases"] + 1)],
            "Acceptance IDs missing, duplicated or out of order")
    for check in checks:
        require(len(check) == 8 and all(check) and check[5] == "PASS" and "Agent-" in check[6],
                check[0] + " acceptance incomplete")
        paths = re.findall(r"\]\(([^)]+)\)", check[4])
        require(paths and all((TEST / p).is_file() for p in paths), check[0] + " acceptance evidence")
    defects = rows(read(TEST / "release_defects.md"), r"[A-Z]+-[A-Z]?\d{2}")
    require(len({d[0] for d in defects}) == len(defects) == LIMITS["verifiedFixes"] and
            Counter(d[1] for d in defects) == {"P1": 2, "P2": 5, "P3": 1} and
            all(d[-1].startswith("已关闭") for d in defects), "Review fixes")
    print(f"R4 ledger unchanged, R5 outcomes {LIMITS['cases']}, {len(checks)} acceptance rows, {len(defects)} fixes")


def replay():
    suites = json.loads(read(EV / "replay/replay.json"))["suites"]
    require(len(suites) == 6 and sum(s["groups"] for s in suites.values()) == 72
            and sum(s["requests"] for s in suites.values()) == 1227, "Isolated suites")
    for name, suite in suites.items():
        expected = f"PASS groups={suite['groups']} requests={suite['requests']} "
        require(expected in read(EV / "replay" / (name + ".txt")) and
                sum(r[-1] for r in suite["counts"]) == suite["requests"], "Suite " + name)
    cases = json.loads(read(EV / "replay/cases.json"))
    require(set(cases) == {"E2E-" + x for x in "ABCDEFGH"} and
            all(c["status"] == "PASS" and c["actual"] for c in cases.values()) and
            sum(c["requests"] for c in cases.values()) + 1 == suites["businesse2e"]["requests"], "E2E")
    fresh = read(EV / "fresh.txt")
    require(all(s in fresh for s in ("waiting UPDATE processes=2, exits=0/5", "IT-03 PASS", "DB-06 PASS",
                                     "51204", "547", "51200")), "Activation and migration")
    print("6 isolated HTTP suites, 72 groups, 1227 requests, A-H and first-use tests matched")


def independent():
    api = read(QA / "api.txt")
    deploy = read(QA / "deployment.txt")
    gui = read(QA / "gui.txt")
    audit = read(QA / "audit.txt")
    defined = [r[0] for r in rows(read(EV / "qa/cases.md"), r"QA-[A-F]\d{2}")]
    passed = re.findall(r"^PASS (QA-[A-F]\d{2}) ", deploy + "\n" + api, re.M)
    require("PASS complete 17-step GUI scenario with post-restart UI and SQL verification" in gui and
            gui.count("PASS explicit logout") == 4 and gui.count("PASS client closed normally") == 2 and
            "PASS duplicate start" in gui and len(list(QA.glob("*.png"))) == 9, "Release windows")
    report = read(TEST / "round5_verification.md")
    require("管理员只读复核（首次运行）" in report and "重启后管理员复核" not in report,
            "Admin screenshot caption")
    first, second = gui.split("PASS client closed normally, launcher stopped the owned server", 1)
    require(first.count("CAPTURE admin_confirm ") == 1 and "CAPTURE admin_confirm " not in second and
            0 <= second.find("PASS packaged client ") < second.find("read-only admin=True")
            < second.find("PASS SQL total/available/occupied/active/returned/cancelled=2/2/0/0/1/1")
            < second.find("PASS complete 17-step GUI scenario"), "Admin evidence order")
    require(re.findall(r"^PASS SQL total/available/occupied/active/returned/cancelled=([0-9/]+)", gui, re.M)
            == ["2/2/0/0/0/0", "2/1/1/1/0/0", "2/2/0/0/1/0", "2/1/1/1/1/0", "2/2/0/0/1/1",
                "2/2/0/0/1/1"], "GUI vs SQL transitions")
    layouts = re.findall(r"^QA-F01 simulation (\d+x\d+) DPR ([\d.]+) .* PNG (\d+)$", audit, re.M)
    require(len(layouts) == 6 and sum(int(n) for _, _, n in layouts) == 42 and
            {(a, b) for a, b, _ in layouts} == {(a, b) for a in ("1366x768", "1920x1080")
                                                 for b in ("1", "1.25", "1.5")}, "Simulated combinations")
    require("UI-08 real 2560x1440 125%, requested six physical settings NOT RUN" in audit
            and "E2E-03 PASS" in audit and "E2E-04 PARTIAL" in audit, "Manual limits")
    require(len(set(defined)) == len(defined) == LIMITS["independentCases"] and
            sorted(passed + ["QA-D01", "QA-F01", "QA-F02"]) == sorted(defined), "QA coverage")
    replies = re.findall(r"^HTTP (\w+) (\S+) (\d+) (\d+)$", api, re.M)
    actual = {(m, path) for m, path, code, n in replies if code.startswith("2") and int(n) > 0}
    routes = [MANIFEST["routes"][k].split() for k in R5["implemented"]]
    expected = {(m, re.sub(r"\{[^/{}]+\}", "{id}", p)) for m, p, _ in routes}
    require(actual == expected and len(actual) == 36 and len(replies) == 79 and
            sum(int(r[-1]) for r in replies) == 140, "QA method, path and status counts")
    require(len(re.findall(r"^FAULT .*observed sequence=1, HTTP 500 INTERNAL_ERROR$", api, re.M)) == 4 and
            len(re.findall(r"^RACE .* SQL blocked sessions 1 then 2, HTTP ", api, re.M)) == 4, "Fault and lock evidence")
    print(f"{len(defined)} independent cases, {len(actual)} successful routes, 140 requests, 6 GUI/SQL snapshots")


def records():
    db = read(EV / "recovery.txt")
    require("PASS same backup set" in db and db.count("independent restore from a full COPY_ONLY backup, "
            "checksummed, no REPLACE") == LIMITS["restores"], "Restore history")
    for name in ("LibrarySystem_R5_Package_Named", "LibrarySystem_R5_QA_Named"):
        require(f"RESTORE DATABASE [{name}] WITH MOVE, CHECKSUM, RECOVERY PASS" in db and
                f"DBCC CHECKDB PASS [{name}]" in db, "Extracted restore " + name)
    for table, count in R5["deliveryRows"].items():
        require(f"{table}={count} " in db and count >= 3 and "Source/restored comparison PASS " + table in db,
                "Source readback " + table)
    build = read(EV / "build.txt")
    counts = re.findall(r"100% tests passed, 0 tests failed out of (\d+)", build)
    require(counts == ["14", "14", "2", "12", "14", "14"] and "PASS Qt Test capture_guard" in build,
            "Final build, split targets and extracted source")
    audit = json.loads(read(EV / "report/report_audit.json"))
    pages = audit["trace"]
    require([p["page"] for p in pages] == list(range(1, 31)) and audit["headings"] == 56
            and audit["toc_entries"] == 28 and audit["checks"]["group_size"] == 1
            and audit["checks"]["group_verified"], "Report and member check")
    for key, n in (("figures", 20), ("tables", 21)):
        require([i for page in pages for i in page[key]] == list(range(1, n+1)), key)
    require(len(audit["screens_sha256"]) == 13, "Number of original Qt windows")
    for key, digest in audit["screens_sha256"].items():
        require(sha256((EV / "gui" / (key + ".png")).read_bytes()).hexdigest() == digest,
                "Report screenshot " + key)
    print("8 restores, 7 tables, 6 CTest runs, report 30 pages / 20 figures / 21 tables / 13 original Qt captures")
    return audit


def archive(path, audit, extracted=None):
    digest = sha256(path.read_bytes()).hexdigest()
    notes = read(NOTES)
    published = re.findall(r"^\| `([^`]+)` \| ([0-9,]+) \| `([a-f0-9]{64})` \|$", notes, re.M)
    require(len(published) == 10, "Release manifest incomplete")
    require(digest == LIMITS["archiveSha256"], "Unrecognized course archive")
    observed = {("LibrarySystem_R5_Candidate.zip", f"{path.stat().st_size:,}", digest)}
    with ZipFile(path) as zipped:
        entries = zipped.namelist()
        require(zipped.testzip() is None and len(set(entries)) == len(entries) == LIMITS["archiveFiles"]
                and all(n.startswith(ARCHIVE_ROOT) for n in entries), "ZIP CRC or entries")
        sums = zipped.read(ARCHIVE_ROOT + "SHA256SUMS.txt")
        lines = [line.split("  ", 1) for line in sums.decode("utf-8").splitlines()]
        require(len(lines) == len(entries)-1 and {ARCHIVE_ROOT+n for _, n in lines} ==
                set(entries) - {ARCHIVE_ROOT+"SHA256SUMS.txt"}, "Manifest membership")
        observed.add(("SHA256SUMS.txt", f"{len(sums):,}", sha256(sums).hexdigest()))
        if extracted is not None:
            # A RAR tool can change container bytes. Compare its extracted files with the approved ZIP.
            require(extracted.is_dir() and not extracted.is_symlink(), "Select an extracted candidate directory")
            actual = set()
            for item in extracted.rglob("*"):
                require(not item.is_symlink() and not getattr(item, "is_junction", lambda: False)(),
                        "Unexpected link in extracted files")
                if item.is_file():
                    actual.add(item.relative_to(extracted).as_posix())
            require(actual == {name for _, name in lines} | {"SHA256SUMS.txt"}, "Extracted file set differs")
            require((extracted / "SHA256SUMS.txt").read_bytes() == sums, "Extracted manifest differs")
        for wanted, name in lines:
            data = zipped.read(ARCHIVE_ROOT + name)
            require(sha256(data).hexdigest() == wanted, "Incorrect member digest")
            if extracted is not None:
                require((extracted / name).read_bytes() == data, "Extracted file content differs")
            ext = Path(name).suffix[1:]
            if ext in ("exe", "bak", "docx", "pdf"):
                observed.add((name, f"{len(data):,}", wanted))
            if name.startswith("01_设计文档/"):
                require(wanted == audit[ext + "_sha256"], "Report audit")
            if ext == "bak":
                require(wanted == LIMITS["backupSha256"], "Recorded backup")
    require(set(published) == observed, "Check the path, size and digest of every published file")
    if extracted is not None:
        print(f"Verified {len(entries)} extracted files against the approved ZIP")
    print(f"Verified archive SHA-256 and CRC for {len(entries)} entries, {len(lines)} file hashes")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--archive", type=Path, help="Optional unmodified local ZIP")
    cli.add_argument("--extracted", type=Path, help="Compare the contents of an extracted folder to --archive")
    args = cli.parse_args()
    if args.extracted and not args.archive:
        cli.error("--extracted requires the reference ZIP in --archive")
    require(MANIFEST["current"] == "R5", "Run the R5 checks from the release branch")
    subprocess.run(["git", "merge-base", "--is-ancestor", LIMITS["sourceCommit"], "HEAD"], cwd=ROOT, check=True)
    subprocess.run(["git", "diff", "--quiet", LIMITS["sourceCommit"], "--", "src", "include", "cmake",
                    "config", "CMakeLists.txt", "CMakePresets.json", "tools/release", "tools/distribution",
                    "tools/release_database", "database/scripts", "tests/gui_driver.cpp"], cwd=ROOT, check=True)
    cross_reference()
    replay()
    independent()
    audit = records()
    if args.archive:
        archive(args.archive, audit, args.extracted)
    else:
        print("ZIP NOT RUN (pass --archive to include the private local candidate)")
    print("R5 evidence cross-check PASS")


if __name__ == "__main__":
    main()
