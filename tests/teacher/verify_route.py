"""Run the teacher route from a fresh isolated Qt Test build and a real packaged server."""
from pathlib import Path
import json
import os
import secrets
import shutil
import socket
import string
import subprocess as sp
import sys
import tempfile
import time
import traceback
from urllib.request import build_opener, ProxyHandler

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import course_access as course
from course_access import require
from teacher_delivery import APPROVED, verify_input

DB = "LibrarySystem_R5_QA_R52Trial"
BUILD = ROOT / "build/verification/r52"
APP = BUILD / "teacher/bin/Release/LibraryClient.exe"
SDK = ROOT / "build/deps/qt-6.12.1"
HOST = "127.0.0.1"
RUNTIME = course.FOLDER / "03_程序/可运行程序"


def read(sql):
    statement = "SET NOCOUNT ON; IF DB_NAME() <> N'" + DB + "' THROW 51000,'target',1; " + sql
    result = sp.run(["sqlcmd", "-E", "-C", "-S", r".\SQLEXPRESS", "-d", DB, "-W", "-h", "-1", "-b", "-l", "5",
                     "-Q", statement], capture_output=True, check=True, timeout=10)
    return result.stdout.decode("ascii").split()


def clean_restore():
    require(read("""SELECT COUNT(*) FROM msdb.dbo.restorehistory r JOIN msdb.dbo.backupset b
        ON r.backup_set_id=b.backup_set_id WHERE r.destination_database_name=DB_NAME()
        AND b.database_name='LibrarySystem' AND r.[replace]=0 AND r.restore_type='D'
        AND b.type='D' AND b.has_backup_checksums=1 AND b.is_copy_only=1;
        SELECT COUNT(*) FROM dbo.Readers WHERE ReaderNumber='20269991';
        SELECT COUNT(*) FROM dbo.Accounts WHERE LoginName='20269991';
        SELECT COUNT(*) FROM dbo.BookCategories WHERE CategoryName LIKE N'评阅测试%';
        SELECT COUNT(*) FROM dbo.ReaderCategories WHERE CategoryName LIKE N'评阅测试%';
        SELECT COUNT(*) FROM dbo.Books WHERE Title=N'评阅测试图书';
        SELECT COUNT(*) FROM dbo.Loans WHERE ReaderID=1 AND LoanStatus='BORROWED';
        SELECT COUNT(*) FROM dbo.Loans WHERE ReaderID=2 AND LoanStatus='BORROWED';
        SELECT COUNT(*) FROM dbo.Books WHERE BookID=1 AND Title=N'呐喊';""") ==
            ["1", "0", "0", "0", "0", "0", "0", "3", "1"], "Need an isolated, restored and available fixture")
    return int(read("SELECT MAX(LoanID) FROM dbo.Loans")[0])


def checkpoints(start):
    stock = f"""SELECT TotalCopies,AvailableCopies FROM dbo.BookInventory WHERE BookID=1;
        SELECT COUNT(*) FROM dbo.BookCopies c WHERE c.IsBorrowed <>
        CASE WHEN EXISTS(SELECT 1 FROM dbo.Loans l WHERE l.CopyID=c.CopyID AND LoanStatus='BORROWED')
        THEN 1 ELSE 0 END;
        SELECT COUNT(*) FROM dbo.Loans WHERE ReaderID=2 AND LoanStatus='BORROWED';
        SELECT COUNT(*) FROM dbo.Loans WHERE LoanID>{start};
        SELECT LoanStatus FROM dbo.Loans l JOIN dbo.BookCopies c ON l.CopyID=c.CopyID
        WHERE LoanID>{start} AND c.BookID=1 AND l.ReaderID=1 AND BorrowPeriodDaysSnapshot=30
        AND ReaderCategorySnapshot=N'本科生' AND DATEADD(day,30,BorrowedAt)=DueAt ORDER BY LoanID;"""
    no_books = """SELECT COUNT(*) FROM dbo.Books WHERE Title=N'评阅测试图书';
        SELECT COUNT(*) FROM dbo.BookCategories WHERE CategoryName LIKE N'评阅测试%';"""
    book = """SELECT COUNT(*) FROM dbo.Books b JOIN dbo.BookCategories k ON b.BookCategoryID=k.BookCategoryID
        JOIN dbo.BookInventory i ON b.BookID=i.BookID WHERE Title=N'评阅测试图书' AND Publisher IS NULL
        AND ISBN IS NULL AND CategoryName=N'评阅测试类别A' AND TotalCopies=0 AND Author=N'{}';"""
    rules = """SELECT MaxBorrowCount, BorrowPeriodDays FROM dbo.ReaderCategories
        WHERE CategoryName=N'评阅测试读者类别';"""
    named = """SELECT COUNT(*) FROM dbo.Readers r JOIN dbo.ReaderCategories c ON r.ReaderCategoryID=c.ReaderCategoryID
        JOIN dbo.Accounts a ON a.ReaderID=r.ReaderID WHERE r.ReaderNumber='20269991' AND a.LoginName=r.ReaderNumber
        AND r.DisplayName=N'{}' AND r.IsActive=1 AND a.IsEnabled=1 AND a.RoleCode='READER'
        AND CategoryName=N'评阅测试读者类别' AND MaxBorrowCount=2 AND BorrowPeriodDays=21;"""
    final = (stock, "3 3 0 3 2 RETURNED CANCELLED")
    return {
        "admin": (stock, "3 3 0 3 0"), "reader": (stock, "3 3 0 3 0"),
        "borrow": (stock, "3 2 0 3 1 BORROWED"), "returned": (stock, "3 3 0 3 1 RETURNED"),
        "second_borrow": (stock, "3 2 0 3 2 RETURNED BORROWED"),
        "cancelled": final, "reader_history": final, "quota": final, "admin_history": final,
        "core_complete": final,
        "category": ("SELECT COUNT(*) FROM dbo.BookCategories WHERE CategoryName=N'评阅测试类别A'", "1"),
        "zero_copies": (book.format("林舟"), "1"), "author": (book.format("林舟甲"), "1"),
        "protected_book_category": (book.format("林舟甲"), "1"),
        "removed_books": (no_books, "0 0"), "period14": (rules, "2 14"), "period21": (rules, "2 21"),
        "enrolled": (named.format("林晓"), "1"), "renamed": (named.format("林晓宁"), "1"),
        "protected_reader_category": (named.format("林晓宁"), "1"),
        "removed_readers": (no_books + """SELECT COUNT(*) FROM dbo.Readers WHERE ReaderNumber='20269991';
            SELECT COUNT(*) FROM dbo.Accounts WHERE LoginName='20269991';
            SELECT COUNT(*) FROM dbo.ReaderCategories WHERE CategoryName LIKE N'评阅测试%';""", "0 0 0 0 0")
    }


def gui(port, run, checks):
    env = os.environ.copy()
    env["QT_QPA_PLATFORM"] = "windows"
    env["QT_QPA_PLATFORM_PLUGIN_PATH"] = str(SDK / "plugins/platforms")
    env["PATH"] = str(SDK / "bin") + os.pathsep + env["PATH"]
    values = dict(zip(("admin", "reader", "full"), course.passwords()))
    values["temp"] = "T7" + "".join(secrets.choice(string.ascii_letters + string.digits) for _ in range(10))
    inputs = dict(evidence=str(run), trial=DB, **values)
    log = run / "steps.txt"
    then = time.monotonic()
    with sp.Popen([APP, "--ui-test", "--port", str(port)], stdin=sp.PIPE, stdout=sp.DEVNULL,
                  stderr=sp.DEVNULL, cwd=APP.parent, env=env) as proc:
        try:
            proc.stdin.write(json.dumps(inputs).encode())
            proc.stdin.close()
            pending = list(checks)
            while proc.poll() is None:
                require(time.monotonic()-then < 120, "GUI deadline")
                lines = log.read_text(encoding="utf8").splitlines() if log.exists() else []
                if pending and "CHECK " + pending[0] in lines:
                    name = pending.pop(0)
                    sql, expected = checks[name]
                    require(" ".join(read(sql)) == expected, "independent SQL comparison")
                    print(f"PASS Qt + SQL {name} [{expected}] {time.monotonic()-then:.3f}s", flush=True)
                    (run / (name + ".ok")).touch(exist_ok=False)
                time.sleep(.03)
            if log.exists():
                trace = log.read_text(encoding="utf8")
                require(all(value not in trace for value in values.values()), "test output")
                print("Qt final marker:", trace.splitlines()[-1])
            require(not pending and proc.returncode == 0 and trace.endswith("PASS\n"), "Qt route")
        finally:
            if proc.poll() is None:
                proc.terminate()
    print(f"PASS Qt Test timed route incl SQL checks {time.monotonic()-then:.3f}s")


def main():
    require(APP.exists(), "Build tests/teacher first")
    require(verify_input(course.inventory(course.FOLDER)) == APPROVED, "Unapproved input")
    start = clean_restore()
    run = Path(tempfile.mkdtemp(prefix="实测 评阅 ", dir=BUILD))
    print("Independent target:", DB, "Prior max loan:", start, flush=True)
    runtime = run / "可运行程序"
    shutil.copytree(RUNTIME, runtime)
    path = runtime / "config/server.json"
    obj = json.loads(path.read_bytes())
    require(obj["database"]["server"] == r".\SQLEXPRESS" and obj["database"]["name"] == "LibrarySystem",
            "Unexpected defaults")
    with socket.socket() as s:
        s.bind((HOST, 0))
        port = s.getsockname()[1]
    obj["http"]["port"] = port
    obj["database"]["name"] = DB
    path.write_text(json.dumps(obj, indent=2), encoding="utf8")

    def launch(arg):
        exe = runtime / "scripts/LibraryLauncher.exe"
        sp.run([exe, arg, "--quiet"], capture_output=True, check=True, timeout=25, cwd=runtime,
               creationflags=sp.CREATE_NO_WINDOW)

    since = time.monotonic()
    launch("--server-only")
    try:
        require(json.loads(path.read_bytes()) == obj, "Wrong test configuration")
        with build_opener(ProxyHandler({})).open(f"http://{HOST}:{port}/api/health", timeout=5) as reply:
            require(reply.status == 200, "Health")
        print(f"PASS course launcher + HTTP health {time.monotonic()-since:.3f}s")
        client = runtime / "client/LibraryClient.exe"
        sp.run([client, "--port", str(port), "--smoke-test", "--snapshot", run / "health.png"],
               capture_output=True, cwd=runtime, timeout=20, check=True)
        print("PASS packaged Qt client health via configured port")
        gui(port, run, checkpoints(start))
    finally:
        launch("--stop")
        print("PASS stopped only the isolated launcher's server")
    sql, result = checkpoints(start)["core_complete"]
    require(" ".join(read(sql)) == result, "persistence")
    print("PASS persisted terminal loan rows and consistent copies")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        frames = [(f.name, f.lineno) for f in traceback.extract_tb(error.__traceback__)]
        sys.exit(f"FAIL {type(error).__name__} at {frames}. No private data printed.")
