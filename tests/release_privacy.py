"""Consume protected strings from the anonymous pipe. Print aggregate counts only."""
import io
import json
from pathlib import Path
import sys
from zipfile import ZipFile

from pypdf import PdfReader


def inspect(archive):
    values = json.loads(sys.stdin.buffer.read())
    if len(values) != 21 or min(map(len, values)) < 15 or len(set(values[:3])) != 3 or set(values[:3]) & set(values[3:]):
        raise ValueError
    search = [v.encode(enc) for v in values for enc in ("utf-8", "utf-16-le", "utf-16-be")]

    def check(body):
        if any(key in body for key in search):
            raise ValueError

    pages = xml = files = 0
    with ZipFile(archive) as z:
        for entry in z.namelist():
            data = z.read(entry)
            files += 1
            check(data)
            if entry.endswith(".docx"):
                with ZipFile(io.BytesIO(data)) as document:
                    for part in document.namelist():
                        check(document.read(part))
                        xml += int(part.endswith(".xml"))
            elif entry.endswith(".pdf"):
                book = PdfReader(io.BytesIO(data))
                check(str(book.metadata).encode("utf-8"))
                for page in book.pages:
                    text = page.extract_text()
                    if not text or len(text.strip()) < 15:
                        raise ValueError
                    check(text.encode("utf-8"))
                    if Path.home().as_posix().casefold() in text.replace(chr(92), "/").casefold():
                        raise ValueError
                    pages += 1
    if pages != 35 or files != 198 or xml < 5:
        raise ValueError
    print(f"PASS ZIP members={files}, XML parts={xml}, PDF pages={pages}, matches=0")
    print("PASS no reused demonstration credentials, compared 3 course and 18 development/test values")


if __name__ == "__main__":
    try:
        inspect(sys.argv[1])
    except Exception:
        sys.exit("Privacy verification failed. Diagnostic data withheld.")
