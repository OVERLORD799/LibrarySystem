"""R5.1 and R5.2 directory verification. Invoke through release_privacy.ps1 -Candidate."""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import re
import subprocess
import sys
import unicodedata

import pdfplumber
from pypdf import PdfReader
import pypdfium2 as pdfium

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tests"))
import course_access as course
import teacher_delivery as delivery
from course_access import CARD, FIRST, GUIDE, LOGINS, REVIEW, SUMS, require
from release_privacy import check_bytes, read_private_values, scan

ROLES = ("系统管理员", "普通读者", "额度已满读者")


def approved(name, page):
    # No basename matching, parent traversal, PDF metadata, other pages or other archives.
    return (page is None and name in (FIRST, CARD)) or (name == GUIDE and page == 1)


def check_text(data, demos):
    require(data.startswith(b"\xef\xbb\xbf"), "Expected UTF-8 BOM")
    text = data.decode("utf-8-sig")
    lines = text.splitlines()
    require("\r\n".join(lines) + "\r\n" == text, "Windows line endings")
    for i, (login, value) in enumerate(zip(LOGINS, demos)):
        k = 2 + 4*i
        require(lines[k].startswith(ROLES[i]) and lines[k+1] == "登录名：" + login
                and lines[k+2] == "密码：" + value, "Role, login or exact value")
    require(all(sum(2 if unicodedata.east_asian_width(c) in ("F", "W") else 1 for c in line) <= 60
                for line in lines[:13]), "First screen")
    require("仅供本课程" in text and "先恢复数据库" in text and "单独提供" not in text, "Instructions")


def check_pdf(data, demos, pages=3):
    reader = PdfReader(BytesIO(data))
    require(len(reader.pages) == len(reader.outline) == pages and not reader.is_encrypted, "PDF pages")
    require(all("单独提供" not in p.extract_text() for p in reader.pages), "Obsolete instruction")
    with pdfplumber.open(BytesIO(data)) as manual, pdfium.PdfDocument(data) as pdf:
        first = manual.pages[0]
        page = pdf[0]
        selection = page.get_textpage()
        require(316 < first.height / 2, "Account box position")
        titles = ("身份", "登录名", "登录密码", "推荐体验功能")
        columns = (42, 141, 222, 381, 553)
        for n, title in enumerate(titles):
            require(first.crop((columns[n], 158, columns[n+1], 190)).extract_text() == title, "Heading")
        for i, (login, value) in enumerate(zip(LOGINS, demos)):
            y = 215 + 42*i
            require(ROLES[i] in first.crop((42, y-20, 141, y+12)).extract_text(), "PDF role")
            for left, right, expected in ((143, 220, login), (224, 379, value)):
                cell = first.crop((left, y-17, right, y+15))
                require(cell.extract_text() == expected and len(cell.chars) == len(expected), "Cell text")
                require(all(c["fontname"].endswith("Consolas") and left < c["x0"] and c["x1"] < right
                            for c in cell.chars), "Cell typeface or overflow")
                copied = selection.get_text_bounded(left, first.height-y-17, right, first.height-y+18)
                require(copied == expected, "Untrimmed PDFium selection")


def reject_leaks(values):
    sample = "\n".join(values[:3]).encode()
    cases = [(delivery.QUICK, 1, sample), (delivery.DB, 1, sample), (REVIEW, None, sample),
             (GUIDE, 6, sample), (GUIDE, 2, sample), (GUIDE, None, sample), ("source/" + CARD, None, sample),
             (CARD, None, sample + values[3].encode()), (FIRST, None, sample + values[0].encode()),
             (GUIDE, 1, sample + values[1].encode("utf-16-le")), (CARD, None, b"")]
    for name, page, data in cases:
        try:
            check_bytes(data, values, approved(name, page))
        except ValueError:
            continue
        raise ValueError("Leak probe passed unexpectedly")
    print(f"PASS {len(cases)} in-memory negative probes rejected")


def check_workspace(values):
    def git(*args, data=None):
        return subprocess.check_output(["git", *args], input=data, cwd=ROOT)

    names = git("ls-files", "--cached", "--others", "--exclude-standard", "-z").decode().split("\0")[:-1]
    for name in names:
        check_bytes((ROOT / name).read_bytes(), values)
    ids = {line.split()[1] for line in git("ls-files", "--stage").splitlines()}
    ids.update(line.split()[0] for line in git("rev-list", "--objects", "f6ad12c..HEAD").splitlines())
    stream = BytesIO(git("cat-file", "--batch", data=b"\n".join(ids) + b"\n"))
    for _ in ids:
        size = int(stream.readline().split()[-1])
        check_bytes(stream.read(size), values)
        require(stream.read(1) == b"\n", "Git object")
    for stage in ("r51", "r52"):
        for p in (ROOT / "build/verification" / stage).rglob("*"):
            if p.is_file() and (stage == "r51" or p.suffix.lower() in (".log", ".txt", ".json", ".csv", ".md")):
                check_bytes(p.read_bytes(), values)
    print("PASS working files, index, Git history since R5.1 and verification logs contain no known credentials")


def inspect(folder, historical=False):
    values = read_private_values()
    demos = tuple(values[:3])
    require(demos == course.passwords(), "Card and sealed accounts")
    current = course.inventory(folder)
    latest = not historical
    require((delivery.QUICK in current) == latest, "Wrong folder revision")
    if latest:
        require(delivery.verify_input(current) == delivery.APPROVED, "Unapproved teacher package")
        require(current == delivery.render(current, demos), "Teacher materials regeneration mismatch")
        require(delivery.QUICK in current[FIRST].decode("utf-8-sig").splitlines()[0] and
                delivery.QUICK in current[REVIEW].decode("utf-8-sig").splitlines()[2], "Missing first step")
        print("PASS 201 files, 200 SHA-256 entries, 195 unchanged since R5.1, 5 updated and 1 added")
    else:
        verify_history(current, demos)
    docs = (*course.DOCUMENTS, REVIEW, SUMS) + ((delivery.QUICK, delivery.DB) if latest else ())
    ledger = (ROOT / "docs/07_delivery/release_manifest.md").read_text(encoding="utf8")
    for name in docs:
        data = current[name]
        require(f"| `{name}` | {len(data):,} | `{sha256(data).hexdigest()}` |" in ledger,
                "Delivery ledger differs")

    intro = current[REVIEW].decode("utf-8-sig")
    links = re.findall(r"\]\(([^)]+)\)", intro)
    require(links and all(("## " + link[1:]) in intro if link.startswith("#") else link in current
                          for link in links), "Broken review guide link")
    print(f"PASS {len(links)} course README links resolve inside the delivery folder")
    for name in (FIRST, CARD):
        check_text(current[name], demos)
    check_pdf(current[GUIDE], demos, 6 if latest else 3)
    print("PASS two UTF-8 BOM texts, all accounts within 13 lines, PDF page 1, 6 exact untrimmed cells")
    count, xml, pages = scan(current.items(), values, approved)
    expected = (201, 46) if latest else (200, 35)
    require((count, pages) == expected and xml >= 5, "Incomplete content inspection")
    print(f"PASS {count} files, {xml} XML parts, {pages} PDF pages, 9 approved occurrences, no others")
    print("PASS 18 development/test credentials excluded, 3 course values restricted to three exact locations")
    reject_leaks(values)
    check_workspace(values)


def verify_history(current, demos):
    original = course.baseline()
    require(current.keys() == original.keys() | {CARD, REVIEW}, "Unexpected file set")
    require({k for k in original if current[k] != original[k]} == {FIRST, GUIDE, SUMS}, "Unexpected diff")
    require(current[SUMS] == course.manifest(current) and sha256(current[SUMS]).hexdigest() == course.INDEX_SHA,
            "Unapproved content or checksum")
    require(current == original | course.documents(original, demos), "Regeneration mismatch")
    print("PASS 200 files, 199 SHA-256 entries, 195 original files identical, 3 changed and 2 added")


if __name__ == "__main__":
    try:
        require(sys.argv[2:] in ([], ["--historical-r51"]), "Unsupported options")
        inspect(Path(sys.argv[1]), historical=bool(sys.argv[2:]))
    except Exception as error:
        import traceback
        location = [f.lineno for f in traceback.extract_tb(error.__traceback__) if f.filename == __file__]
        sys.exit(f"FAIL course folder {type(error).__name__} at {location}. Private details withheld.")
