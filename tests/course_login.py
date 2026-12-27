"""Read the R5.1 PDF cells, then log in against the existing untouched restore. No business writes."""
from contextlib import contextmanager
from http.client import HTTPConnection
import json
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import threading

import pypdfium2 as pdfium

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import course_access as course

RESTORE = "LibrarySystem_R5_Screenshots"
HOST = "127.0.0.1"
TABLES = ("BookCategories", "Books", "BookCopies", "ReaderCategories", "Readers", "Accounts", "Loans")
RUNTIME = "03_程序/可运行程序/"


def snapshot():
    # SQL returns only rowset fingerprints. Account data never leaves SQL Server.
    sql = f"""
    SET NOCOUNT ON;
    IF DB_NAME() <> N'{RESTORE}' OR NOT EXISTS (
        SELECT 1 FROM msdb.dbo.restorehistory r JOIN msdb.dbo.backupset b
          ON r.backup_set_id=b.backup_set_id WHERE r.destination_database_name=DB_NAME()
         AND b.database_name='LibrarySystem' AND r.[replace]=0 AND r.restore_type='D' AND b.type='D')
        THROW 51000,'Unexpected restore',1;
    IF (SELECT COUNT(*) FROM dbo.Accounts a
        LEFT JOIN dbo.Readers d ON d.ReaderID=a.ReaderID
        LEFT JOIN dbo.ReaderCategories c ON c.ReaderCategoryID=d.ReaderCategoryID
        CROSS APPLY (SELECT COUNT(*) n FROM dbo.Loans
                     WHERE ReaderID=a.ReaderID AND LoanStatus='BORROWED') x
        WHERE a.IsEnabled=1 AND ((a.LoginName='librarian' AND a.RoleCode='ADMIN' AND a.ReaderID IS NULL)
        OR (a.RoleCode='READER' AND d.IsActive=1 AND a.LoginName=d.ReaderNumber AND (
          (a.LoginName='20260001' AND c.MaxBorrowCount=5 AND x.n=0)
          OR (a.LoginName='20260002' AND c.MaxBorrowCount=3 AND x.n=3))))) <> 3
        THROW 51001,'Unexpected fixture',1;
    """
    for db in ("LibrarySystem", RESTORE):
        for table in TABLES:
            sql += f"""SELECT CONVERT(char(64), HASHBYTES('SHA2_256',
                (SELECT * FROM [{db}].dbo.[{table}] ORDER BY 1 FOR JSON PATH, INCLUDE_NULL_VALUES)),2);
            """
    result = subprocess.run(["sqlcmd", "-S", r".\SQLEXPRESS", "-E", "-C", "-b", "-W", "-l", "5",
                             "-d", RESTORE, "-h", "-1", "-Q", sql], capture_output=True, check=True, timeout=20)
    rows = result.stdout.split()
    course.require(len(rows) == 14 and rows[:7] == rows[7:] and all(len(s) == 64 for s in rows),
                   "Restore no longer matches the demo database")
    return rows


@contextmanager
def service(current):
    root = course.ROOT / "build/verification/r51"
    root.mkdir(parents=True, exist_ok=True)
    config = json.loads(current[RUNTIME + "config/server.json"])
    course.require(config["database"]["server"] == r".\SQLEXPRESS", "Unexpected instance")
    with socket.socket() as s:
        s.bind((HOST, 0))
        port = s.getsockname()[1]
    config["database"]["name"] = RESTORE
    config["http"]["port"] = port
    exe = course.FOLDER / RUNTIME / "server/LibraryServer.exe"
    with tempfile.TemporaryDirectory(dir=root) as temp:
        path = Path(temp) / "server.json"
        path.write_text(json.dumps(config), encoding="utf8")
        with subprocess.Popen([exe, "--config", path, "--require-schema"], cwd=exe.parent,
                              creationflags=subprocess.CREATE_NO_WINDOW, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL) as child:
            try:
                lines = []
                reader = threading.Thread(target=lambda: lines.append(child.stdout.readline()), daemon=True)
                reader.start()
                reader.join(15)
                ready = f"Listening on http://{HOST}:{port}/api/health".encode()
                course.require(lines and lines[0].rstrip() == ready and child.poll() is None, "Startup")
                yield port
            finally:
                if child.poll() is None:
                    child.terminate()
                child.wait(timeout=10)


def request(port, route, expected=200, body=None, bearer=None):
    headers = {}
    if body:
        headers["Content-Type"] = "application/json"
    if bearer:
        headers["Authorization"] = "Bearer " + bearer
    client = HTTPConnection(HOST, port, timeout=10)
    try:
        method = "POST" if route in ("auth/login", "auth/logout") else "GET"
        client.request(method, "/api/" + route, json.dumps(body) if body else None, headers)
        reply = client.getresponse()
        course.require(reply.status == expected, "Unexpected response")
        return json.loads(reply.read())
    finally:
        client.close()


def check():
    current = course.inventory(course.FOLDER)
    course.require(current[course.SUMS] == course.manifest(current) and
                   course.sha256(current[course.SUMS]).hexdigest() == course.INDEX_SHA, "Candidate changed")
    values = course.passwords()
    with pdfium.PdfDocument(current[course.GUIDE]) as document:
        page = document[0]
        text = page.get_textpage()
        credentials = [tuple(text.get_text_bounded(left, course.H-y-17, right, course.H-y+18)
                             for left, right in ((143, 220), (224, 379))) for y in (215, 257, 299)]
    course.require(credentials == list(zip(course.LOGINS, values)), "Select untrimmed cells")
    before = snapshot()
    print("PASS existing LibrarySystem_R5_Screenshots full restore, 7 tables match LibrarySystem")
    with service(current) as port:
        request(port, "health")
        for i, (name, value) in enumerate(credentials):
            payload = {"loginName": name}
            payload["password"] = value
            session = request(port, "auth/login", body=payload)
            key = session["accessToken"]
            role = "READER" if i else "ADMIN"
            course.require(key and session["tokenType"] == "Bearer" and session["role"] == role and
                           session["accountId"] == i + 1 and session["readerId"] == (i or None), "Identity")
            route = ("loans" if i else "admin/loans") + "?status=BORROWED"
            result = request(port, route, bearer=key)
            count = (6, 0, 3)[i]
            course.require(result["total"] == len(result["items"]) == count, "Loan count")
            course.require(request(port, "auth/logout", bearer=key)["ok"] is True, "Logout")
            request(port, route, 401, bearer=key)
            print(f"PASS {name} {role} login=200 read=200 borrowed={count} logout=200 revoked=401")
    course.require(before == snapshot(), "Database contents changed")
    print("PASS isolated server stopped, 14 table fingerprints unchanged, no business writes")


if __name__ == "__main__":
    try:
        check()
    except Exception as error:
        import traceback
        location = [f.lineno for f in traceback.extract_tb(error.__traceback__) if f.filename == __file__]
        sys.exit(f"FAIL course login {type(error).__name__} at {location}. Private details withheld.")
