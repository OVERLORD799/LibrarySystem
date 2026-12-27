"""Consume protected strings from the anonymous pipe. Print aggregate counts only."""
import io
import json
from pathlib import Path
import sys
from zipfile import ZipFile

from pypdf import PdfReader


def read_private_values():
    values = json.loads(sys.stdin.buffer.read())
    if len(values) != 21 or min(map(len, values)) < 15 or len(set(values[:3])) != 3 or set(values[:3]) & set(values[3:]):
        raise ValueError
    return values


def check_bytes(body, values, course_cell=False):
    # A course exception requires exactly one occurrence of each of the three values in UTF-8.
    for index, value in enumerate(values):
        expected = 1 if course_cell and index < 3 else 0
        if body.count(value.encode("utf-8")) != expected:
            raise ValueError
        if any(value.encode(enc) in body for enc in ("utf-16-le", "utf-16-be")):
            raise ValueError


def scan(entries, values, approved=None):
    pages = xml = files = 0
    for entry, data in entries:
        files += 1
        check_bytes(data, values, approved is not None and approved(entry, None))
        if entry.endswith(".docx"):
            with ZipFile(io.BytesIO(data)) as document:
                for part in document.namelist():
                    check_bytes(document.read(part), values)
                    xml += int(part.endswith(".xml"))
        elif entry.endswith(".pdf"):
            book = PdfReader(io.BytesIO(data))
            check_bytes(str(book.metadata).encode("utf-8"), values)
            for number, page in enumerate(book.pages, 1):
                text = page.extract_text()
                if not text or len(text.strip()) < 15:
                    raise ValueError
                check_bytes(text.encode("utf-8"), values, approved is not None and approved(entry, number))
                if Path.home().as_posix().casefold() in text.replace(chr(92), "/").casefold():
                    raise ValueError
                pages += 1
    return files, xml, pages


def inspect(archive):
    values = read_private_values()
    with ZipFile(archive) as z:
        files, xml, pages = scan(((name, z.read(name)) for name in z.namelist()), values)
    if pages != 35 or files != 198 or xml < 5:
        raise ValueError
    print(f"PASS ZIP members={files}, XML parts={xml}, PDF pages={pages}, matches=0")
    print("PASS no reused demonstration credentials, compared 3 course and 18 development/test values")


if __name__ == "__main__":
    try:
        inspect(sys.argv[1])
    except Exception:
        sys.exit("Privacy verification failed. Diagnostic data withheld.")
