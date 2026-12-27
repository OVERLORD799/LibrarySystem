"""真实进程与 SQL Server。凭据只从私有标准输入读取，失败不输出请求、响应或变量值。"""
import argparse
import concurrent.futures
import contextlib
import datetime as dt
import http.client
import json
import re
import secrets
import socket
import subprocess
import sys
import time
import traceback
import uuid
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).resolve().parents[1]
INTEGRATION = "LibrarySystem_Test_Integration"
ADMIN, READER, CHINESE = "demo.admin", "0001", "读者乙"
LOGIN, LOGOUT, HEALTH = "/api/auth/login", "/api/auth/logout", "/api/health"


def require(ok, reason):
    if not ok:
        raise AssertionError(reason)


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class Run:
    def __init__(self, args):
        self.args = args
        self.inputs = json.load(sys.stdin)
        require(set(self.inputs) == {ADMIN, READER, CHINESE}, "credential keys")
        artifact_base = "build/verification/r5/auth" if args.gui_build else "build/verification/swarm/auth"
        self.folder = ROOT / artifact_base / args.configuration / args.suite / uuid.uuid4().hex[:10]
        self.gui_build = args.gui_build or "build/verification/swarm/gui"
        self.folder.mkdir(parents=True)
        self.bin = ROOT / args.build / "bin" / args.configuration
        self.config = ROOT / "config" / ("server.example.json" if args.suite == "dev" else "integration.example.json")
        self.settings = json.loads(self.config.read_text(encoding="utf8"))
        self.db = self.settings["database"]["name"]
        require(self.db == ("LibrarySystem_Dev" if args.suite == "dev" else INTEGRATION) and
                self.settings["database"]["server"] == r".\SQLEXPRESS", "database not allowed")
        self.total = 0
        self.port = free_port()
        self.server = None
        self.count = 0
        self.checks = {}
        self.events = []
        self.spec = yaml.safe_load((ROOT / "docs/04_interfaces/openapi.yaml").read_text(encoding="utf8"))
        self.log("Artifacts " + self.folder.relative_to(ROOT).as_posix())

    def log(self, text):
        print(text, flush=True)
        with (self.folder / "results.txt").open("a", encoding="utf8") as file:
            print(text, file=file)

    def passed(self, name):
        self.total += 1
        self.log("PASS " + name)

    def sql(self, statement, *, write=False):
        if write:
            require(self.db == INTEGRATION, "write outside integration")
        marker = "round2b-integration" if self.db == INTEGRATION else "round2b-dev"
        guard = f"""SET NOCOUNT ON; SET XACT_ABORT ON; SET QUOTED_IDENTIFIER ON; SET ARITHABORT ON;
        IF DB_NAME()<>N'{self.db}' OR NOT EXISTS (SELECT 1 FROM sys.extended_properties
            WHERE class=0 AND name=N'LibrarySystemSchema' AND CONVERT(nvarchar(32),value)='round2b')
            OR NOT EXISTS (SELECT 1 FROM sys.extended_properties WHERE class=0 AND
            name=N'LibrarySystemFixture' AND CONVERT(nvarchar(32),value)=N'{marker}')
            THROW 51500,'Unrecognized fixture',1;"""
        result = subprocess.run(["sqlcmd", "-S", r".\SQLEXPRESS", "-E", "-C", "-b", "-d", self.db,
                                 "-W", "-h", "-1", "-f", "65001", "-Q", guard + statement],
                                capture_output=True, timeout=20)
        require(result.returncode == 0, "SQL guard or statement failed")
        return result.stdout.decode("utf-8-sig").strip()

    def fixture(self):
        return self.sql("""SELECT CONCAT(COUNT(*),':',SUM(CONVERT(int,IsEnabled)),':',
            COUNT(PasswordHash),':',SUM(CASE WHEN LoginName=N'demo.admin' AND AccountID=1
            AND RoleCode='ADMIN' AND ReaderID IS NULL THEN 1 ELSE 0 END),':',
            SUM(CASE WHEN LoginName IN (N'R003',N'R004') AND IsEnabled=0 AND PasswordHash IS NULL
                THEN 1 ELSE 0 END)) FROM dbo.Accounts;
            SELECT COUNT(*) FROM dbo.Accounts a JOIN dbo.Readers r ON r.ReaderID=a.ReaderID
            WHERE a.RoleCode='READER' AND a.LoginName=r.ReaderNumber
                AND ((r.ReaderID=1 AND r.ReaderNumber='0001') OR (r.ReaderID=2 AND r.ReaderNumber=N'读者乙'));""").splitlines()

    def state(self):
        return self.sql("""SELECT CONCAT(AccountID,':',CONVERT(varchar(18),CONVERT(binary(8),AccountVersion),1))
                           FROM dbo.Accounts ORDER BY AccountID""")

    def business_data(self):
        # 完整比较借阅与馆藏行，绝不读取或输出密码列。
        return self.sql("""SELECT * FROM dbo.Loans ORDER BY LoanID;
                           SELECT * FROM dbo.BookCopies ORDER BY CopyID;
                           SELECT * FROM dbo.BookInventory ORDER BY BookID;""")

    def initialize(self):
        require(self.db == INTEGRATION, "integration only")
        start = self.fixture()
        require(start[-1] == "2" and start[0] in {"5:0:0:1:2", "5:3:3:1:2"}, "unexpected or partial fixture")
        base = [self.bin / "LibraryServer.exe", "--config", self.config]

        def invoke(name, data):
            action = ["--initialize-admin"] if name == ADMIN else ["--initialize-reader", name]
            result = subprocess.run([*base, *action], input=data.encode(), capture_output=True, timeout=30)
            require(data.encode() not in result.stdout + result.stderr or not data, "secret echoed")
            return result.returncode

        before = self.state()
        require(invoke(ADMIN, "") == 2 and self.state() == before, "empty private input mutated account")
        self.passed("IT-03 empty stdin leaves accounts intact")
        if start[0] == "5:0:0:1:2":
            with concurrent.futures.ThreadPoolExecutor(2) as pool:
                results = sorted(pool.map(lambda _: invoke(ADMIN, self.inputs[ADMIN]), range(2)))
            require(results == [0, 5], "concurrent initialization")
            self.passed("IT-03 first administrator initialization race exits 0 / 5")
            for name in (READER, CHINESE):
                require(invoke(name, self.inputs[name]) == 0, "reader activation")
            self.passed("FIX-01 two sample activations")
        else:
            self.log("Existing active fixture retained. First activation not repeated.")
        before = self.state()
        for name in self.inputs:
            require(invoke(name, secrets.token_urlsafe()) == 5, "activation overwrote account")
        require(invoke("R003", secrets.token_urlsafe()) == 6 and self.state() == before, "restricted samples")
        self.passed("IT-03 repeated admin/readers blocked; disabled non-sample unchanged")

    def verify_fixture(self):
        require(self.fixture() == ["5:3:3:1:2", "2"], "identity fixture mismatch")
        meta = self.sql("""SELECT CONCAT(COUNT(*),':',MIN(DATALENGTH(PasswordHash)),':',
              MAX(DATALENGTH(PasswordHash))) FROM dbo.Accounts WHERE IsEnabled=1 AND
              CHARINDEX('argon2id',PasswordHash)=2 AND CHARINDEX('m=262144,t=3,p=1',PasswordHash)>0""")
        require(meta == "3:98:98", "unexpected credential format or length")
        self.passed(self.db + " ADMIN=1 READER=2 disabled=2 hashes=3 length=98")

    def start(self, bad=False, clock=False):
        require(self.server is None, "overlapping server")
        self.count += 1
        settings = json.loads(json.dumps(self.settings))
        settings["http"]["port"] = self.port
        if bad:
            settings["database"]["name"] = "LibrarySystem_Missing_" + uuid.uuid4().hex
        config = self.folder / f"server_{self.count}.json"
        config.write_text(json.dumps(settings), encoding="utf8")
        binary = (ROOT / self.args.build / "tests" / self.args.configuration / "auth_clock_server.exe"
                  if clock else self.bin / "LibraryServer.exe")
        with (self.folder / f"server_{self.count}.txt").open("wb") as out:
            self.server = subprocess.Popen([binary, "--config", config], stdin=subprocess.PIPE,
                stdout=out, stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW)
        end = time.monotonic() + 18
        while time.monotonic() < end:
            require(self.server.poll() is None, "server exited at startup")
            try:
                self.call(HEALTH, 503 if bad else 200)
                return
            except (ConnectionRefusedError, ConnectionResetError):
                time.sleep(.07)
        raise AssertionError("server did not listen")

    def set_mode(self, name):
        # 测试控制通道只在独立 clock 进程中存在，实际 LibraryServer 不识别这些输入。
        index = ["normal","almost","exact","expired","short","slowLogin","slowLogout","failure"].index(name)
        self.server.stdin.write(f"{index}\n".encode())
        self.server.stdin.flush()
        path = self.folder / f"server_{self.count}.txt"
        until = time.monotonic() + 4
        while time.monotonic() < until:
            if path.read_text(encoding="utf8").splitlines()[-1:] == [f"Clock mode {index}"]:
                return
            time.sleep(.02)
        raise AssertionError("test clock did not acknowledge")

    def stop(self):
        if self.server is not None:
            self.server.stdin.close()
            if self.server.poll() is None:
                self.server.terminate()
            self.server.wait(timeout=10)
            self.server = None

    def call(self, path, expected, body=None, *, key=None, content_type="application/json",
             method=None, chunked=False, authorization=None, code=None):
        method = method or ("GET" if path.split("?")[0] == HEALTH else "POST")
        if isinstance(body, dict):
            body = json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode()
        headers = {"User-Agent": "R2B-Integration", "Connection": "close"}
        if content_type and body is not None:
            headers["Content-Type"] = content_type
        if key is not None:
            headers["Authorization"] = "Bearer " + key
        if authorization is not None:
            headers["Authorization"] = authorization
        if chunked:
            body = [body[i:i+997] for i in range(0, len(body), 997)]
        with contextlib.closing(http.client.HTTPConnection("127.0.0.1", self.port, timeout=14)) as client:
            client.request(method, path, body=body, headers=headers, encode_chunked=chunked)
            response = client.getresponse()
            require(response.status == expected, f"{method} {path} expected {expected} got {response.status}")
            require(response.version == 11 and response.getheader("Content-Type", "").startswith("application/json")
                    and response.getheader("Cache-Control") == "no-store", f"headers {path} {expected}")
            data = json.loads(response.read())
        route = path.split("?")[0]
        if expected != 404:
            self.validate(route, method, expected, data)
        if code:
            require(data.get("error", {}).get("code") == code, f"error code {path}")
        if expected >= 400:
            raw = json.dumps(data, ensure_ascii=False)
            require(not any(term in raw for term in ["ODBC", "SQLSTATE", self.db, *self.inputs.values()]),
                    "sensitive error text")
        self.events.append((method, route, expected))
        return data

    def validate(self, path, method, status, data):
        key = (path, method, status)
        if key not in self.checks:
            response = self.spec["paths"][path][method.lower()]["responses"][str(status)]
            if "$ref" in response:
                response = self.spec["components"]["responses"][response["$ref"].split("/")[-1]]
            schema = response["content"]["application/json"]["schema"]
            self.checks[key] = Draft202012Validator(
                {"components": self.spec["components"], "allOf": [schema]}, format_checker=FormatChecker())
        require(self.checks[key].is_valid(data), f"OpenAPI response mismatch {method} {path} {status}")

    def login(self, name=ADMIN, expected=200):
        before = dt.datetime.now(dt.timezone.utc)
        payload = {"loginName": name}
        payload["password"] = self.inputs[name]
        result = self.call(LOGIN, expected, payload)
        after = dt.datetime.now(dt.timezone.utc)
        if expected != 200:
            return result
        account, role, reader = {ADMIN: (1, "ADMIN", None), READER: (2, "READER", 1),
                                 CHINESE: (3, "READER", 2)}[name]
        require((result["accountId"], result["role"], result["readerId"]) == (account, role, reader),
                "identity binding")
        require(re.fullmatch(r"[\w-]{43}", result["accessToken"], re.ASCII), "token format")
        issued = dt.datetime.fromisoformat(result["expiresAt"]) - dt.timedelta(hours=2)
        require(before - dt.timedelta(milliseconds=1) <= issued <= after, "fixed lifetime")
        return result["accessToken"]

    def basic(self):
        for name in self.inputs:
            session = self.login(name)
            self.call(HEALTH, 200, key=session)
            require(self.call(LOGOUT, 200, key=session) == {"ok": True}, "ack")
            self.call(LOGOUT, 401, key=session)
        self.passed("API-03/07 login, account, authenticated health, logout and old token for all 3 identities")

    def verify_logs(self):
        logs = b"".join(p.read_bytes() for p in self.folder.rglob("*.txt"))
        require(not any(value.encode() in logs for value in self.inputs.values()), "credential in log")
        require(not re.search(rb"Bearer [a-zA-Z0-9_-]{25,}|argon2id\$|[a-zA-Z0-9_-]{43}", logs), "secret-like data in log")
        self.passed("sanitized server and test logs")

    def run(self):
        before = self.business_data()
        try:
            if self.args.suite != "dev":
                self.initialize()
            self.verify_fixture()
            self.start()
            self.basic()
            if self.args.suite in ("http", "all"):
                from http_cases import exercise
                exercise(self)
            if self.args.suite in ("shutdown", "gui", "all"):
                from gui_cases import exercise_gui
                exercise_gui(self, shutdown_only=self.args.suite == "shutdown")
        finally:
            self.stop()
        require(self.business_data() == before, "loans or inventory changed")
        self.passed("unchanged loans, copies and inventory")
        self.verify_logs()
        self.log(f"PASS groups={self.total} requests={len(self.events)} checked={len(self.checks)} response schemas")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--suite", choices=["dev", "setup", "http", "gui", "all", "shutdown"], required=True)
    parser.add_argument("--configuration", choices=["Release", "Debug"], required=True)
    parser.add_argument("--build", required=True)
    parser.add_argument("--gui-build", help="R5 isolated Qt Test build, separate from the production client")
    try:
        Run(parser.parse_args()).run()
    except Exception as error:
        frames = traceback.extract_tb(error.__traceback__)
        print("FAILED", type(error).__name__, str(error) if isinstance(error, AssertionError) else "",
              [(Path(f.filename).name, f.lineno) for f in frames[-5:]], file=sys.stderr)
        sys.exit(1)
