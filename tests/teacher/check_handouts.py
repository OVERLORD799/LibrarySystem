"""Check published PDFs and save only raster previews cleared of credentials and identity fields."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import subprocess as sp
import sys
from urllib.parse import urlparse

import pdfplumber
from PIL import Image, ImageDraw, ImageFont
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import course_access as course
import teacher_delivery as package
from course_access import require

EVIDENCE = ROOT / "docs/06_testing/evidence/r52"
PDF_DIR = ROOT / "build/verification/r52/rendered"
REPORT = "01_设计文档/图书管理系统设计及开发.pdf"
BACKUP = "02_数据库备份/LibrarySystem.bak"
CONFIG = "03_程序/可运行程序/config/server.json"
SOURCE = "03_程序/项目源代码/"
DOCUMENTS = {"teacher": (package.QUICK, 2), "usage": (course.GUIDE, 6), "database": (package.DB, 8),
             "report": (REPORT, 30)}


def render_page(data, number, doc):
    # Poppler writes a single page to stdout. A private, unredacted raster never goes on disk.
    result = sp.run(["pdftoppm", "-f", str(number), "-l", str(number), "-r", "132", "-singlefile", "-png", "-"],
                    input=data, capture_output=True, timeout=35, check=True)
    picture = Image.open(BytesIO(result.stdout)).convert("RGB")
    scale = picture.width / 595.3
    if doc == "usage" and number == 1:
        box = ImageDraw.Draw(picture)
        for row in range(3):
            y = 193 + 42 * row
            box.rectangle(tuple(round(v * scale) for v in (223, y, 380, y+37)), fill="#ebf0ef")
            box.text((302*scale, (y+18)*scale), "REDACTED", fill="#476660", anchor="mm",
                     font=ImageFont.truetype("consola.ttf", 17))
    if doc == "report" and number in (1, 3):
        top, bottom = (410, 645) if number == 1 else (95, 350)
        ImageDraw.Draw(picture).rectangle((0, top*scale, picture.width, bottom*scale), fill="#ebf0ef")
    require(picture.convert("L").getextrema()[0] < 125, "Empty rendered page")
    return picture


def contact(files, path, cols, width):
    h = round(1.4143 * width)
    rows = (len(files) + cols - 1) // cols
    out = Image.new("RGB", (cols*(width+12)+12, rows*(h+12)+12), "#d9e2df")
    for n, file in enumerate(files):
        with Image.open(file) as page:
            out.paste(page.resize((width, h), Image.Resampling.LANCZOS),
                      ((n % cols)*(width+12)+12, (n // cols)*(h+12)+12))
    out.save(path, optimize=True)


def proof(current):
    values = course.passwords()
    PDF_DIR.mkdir(exist_ok=True, parents=True)
    EVIDENCE.mkdir(exist_ok=True, parents=True)
    for doc, (path, pages) in DOCUMENTS.items():
        data = current[path]
        files = []
        with pdfplumber.open(BytesIO(data)) as source:
            require(len(source.pages) == pages, "Wrong number of pages")
            for i, page in enumerate(source.pages, 1):
                require(abs(page.width-595.3) < .5 and abs(page.height-841.9) < .5, "A4 portrait")
                require(page.chars and all(0 <= c["x0"] <= c["x1"] <= page.width and
                                           0 <= c["top"] <= c["bottom"] <= page.height
                                           for c in page.chars), f"{doc} page {i} bounds")
                if doc == "usage" and i == 1:
                    for row, value in enumerate(values):
                        cells = page.search(value, regex=False)
                        y = 193 + row * 42
                        require(len(cells) == 1 and cells[0]["x0"] > 223 and cells[0]["x1"] < 380 and
                                cells[0]["top"] > y and cells[0]["bottom"] < y+37, "Check mask bounds first")
                picture = render_page(data, i, doc)
                file = PDF_DIR / f"{doc}_{i:02}.png"
                picture.save(file)
                files.append(file)
        if doc == "report":
            for start in range(0, 30, 10):
                contact(files[start:start+10], PDF_DIR / f"report_sheet_{start+1}.png", 5, 310)
        else:
            contact(files, EVIDENCE / (doc+".png"), 2 if doc == "teacher" else pages//2,
                    820 if doc == "teacher" else 520)
        print(f"PASS {doc} {pages} A4 pages rasterized with Poppler at 132 dpi, bounds and ink, SHA256 {sha256(data).hexdigest()}", flush=True)


def report_schema(report):
    fields = []
    for body in report[23:26]:
        for line in body.splitlines():
            table = re.search(r"表\s*1[0-6].*?（([A-Za-z]+)）", line)
            if table:
                name = table.group(1)
            field = re.match(r"^([A-Za-z]+) (\w+(?:\(\d+\))?) (是|否) ", line)
            if field:
                fields.append((name, field[1], field[2], int(field[3] == "是")))
    query = """SET NOCOUNT ON;
        SELECT t.name, c.name, CASE WHEN y.name='timestamp' THEN 'rowversion'
        WHEN y.name='datetime2' THEN CONCAT(y.name,'(',c.scale,')')
        WHEN y.name IN ('varchar','nvarchar') THEN CONCAT(y.name,'(',c.max_length/IIF(y.name='nvarchar',2,1),')')
        ELSE y.name END, c.is_nullable
        FROM sys.tables AS t JOIN sys.columns AS c ON t.object_id=c.object_id
        JOIN sys.types AS y ON y.user_type_id=c.user_type_id WHERE t.is_ms_shipped=0;"""
    require(len(fields) == 38 and len({f[0] for f in fields}) == 7, "Report column count")
    for db in ("LibrarySystem_R5_Screenshots", "LibrarySystem_R5_QA_R52Trial"):
        reply = sp.run(["sqlcmd", "-S", r".\SQLEXPRESS", "-E", "-C", "-d", db, "-b", "-l", "5", "-W",
                        "-h", "-1", "-Q", query], capture_output=True, check=True, timeout=15)
        actual = [(*row.split()[:3], int(row.split()[3])) for row in reply.stdout.decode("ascii").splitlines() if row.strip()]
        require(sorted(fields) == sorted(actual), "Restored metadata differing from report")
        print("PASS", db, "7 tables/38 columns vs report pp.24-26, names/types/length/scale/nullability")


def content(files):
    def pages(name):
        return [p.extract_text() for p in PdfReader(BytesIO(files[name])).pages]
    guide = pages(package.QUICK)
    db = pages(package.DB)
    manual = pages(course.GUIDE)
    report = pages(REPORT)
    require([int(n) for n in re.findall(r"^([1-9])$", guide[1], re.M)] ==
            [8, 6, 6, 2, 2, 1, 5, 1, 1, 4, 2, 1, 1, 2, 2, 2, 2, 2], "Scores")
    require(all(login in guide[0] for login in course.LOGINS) and
            "《数据库恢复说明》第 6 页" in guide[0] and "3 / 3" in guide[0], "Quick route")
    require(all(term in body for term, body in (
        ("关闭并刷新", manual[1]), ("自动取消", manual[3]), ("林舟甲", manual[3]),
        ("林晓宁", manual[4]), ("20269991", manual[4]), ("关于删除操作", manual[5]),
        ("逻辑撤销", manual[5]), ("《呐喊》", report[29]), ("AccountVersion", report[24]),
        ("verify.sql", db[4]), ("未实测", db[6]), ("3169", db[7]))), "Content anchors")
    for page, figure in [(6, 4), (10, 11)]:
        require(re.search(r"图\s*" + str(figure) + r"\D", report[page-1]), "Report figure")
    print("PASS 18 score rows in course order, 20+5+11+14=50, report and route anchors")
    config = json.JSONDecoder().raw_decode(db[5][db[5].index("{"):])[0]
    require(config == json.loads(files[CONFIG]), "Default JSON")
    digest = sha256(files[BACKUP]).hexdigest()
    require(digest in db[4].lower() and digest.encode() in files["02_数据库备份/restore_course.ps1"].lower(),
            "Backup hash")
    require(re.findall(r"^\d{2}$", db[2] + "\n" + db[3], re.M) == [f"{i:02}" for i in range(1, 17)],
            "Manual steps")
    targets, urls = [], []
    pdf = PdfReader(BytesIO(files[package.DB]))
    for page in pdf.pages:
        for ref in page.get("/Annots", []):
            obj = ref.get_object()
            if "/Dest" in obj:
                targets.append(pdf.get_page_number(obj["/Dest"][0].get_object()) + 1)
            else:
                urls.append(obj["/A"]["/URI"])
    require(targets == [2, 3, 5, 6, 7, 8] and len(set(urls)) == 10 and
            all(urlparse(u).scheme == "https" and urlparse(u).hostname in ("www.microsoft.com", "learn.microsoft.com")
                for u in urls), "Recovery links")
    print("PASS restore pp.3-4 steps 01-16, package JSON, media hash, 6 internal links, 10 Microsoft link targets")
    intro = files["README.md"].decode("utf-8-sig")
    for rel, names in (
        ("src/client/loans/loan_api.cpp", ("LoanApi::submit",)),
        ("src/server/main.cpp", ("wmain", "run", "loadConfig")),
        ("src/server/infra/config.cpp", ("loadConfig",)),
        ("src/server/loans/loan_handler.cpp", ("registerRoutes",)),
        ("src/server/loans/loan_service.cpp", ("borrowBook", "writeLoan")),
        ("src/server/loans/sql_loan_store.cpp", ("claimOneCopy", "insertLoan")),
        ("src/server/loans/contracts.hpp", ("isActive", "maxBorrowCount", "dueAt", "copyId")),
        ("include/library/domain.hpp", ("using Id", "using Instant")),
        ("database/scripts/01_schema.sql", ("UX_Loans_ActiveCopy",)),
        ("database/scripts/06_course.sql", ("AccountVersion",))):
        text = files[SOURCE+rel].decode("utf-8-sig")
        require(SOURCE + rel in intro and all(n in text for n in names), "Source check " + rel)
    for entry in (CONFIG, BACKUP, "02_数据库备份/verify.sql", "02_数据库备份/restore_course.ps1",
                  "03_程序/可运行程序/启动程序.bat", "03_程序/可运行程序/停止服务.bat",
                  "03_程序/项目源代码/源代码构建说明.txt"):
        require(entry in files, "Missing file")
    print("PASS local package routes and 10 referenced code/DDL entry checks")
    report_schema(report)


if __name__ == "__main__":
    try:
        data = course.inventory(course.FOLDER)
        require(package.verify_input(data) == package.APPROVED, "Approved candidate")
        if "--render" in sys.argv:
            proof(data)
        content(data)
    except Exception as error:
        import traceback
        frames = [(f.name, f.lineno) for f in traceback.extract_tb(error.__traceback__)]
        sys.exit(f"FAIL {type(error).__name__} {frames}. Details withheld.")
