"""Shared loopback fixture. Only four named databases, no user-supplied connection strings."""
import argparse
import contextlib
import http.client
import json
import re
import subprocess
import sys
import time
import traceback
import uuid
from pathlib import Path
from urllib.parse import urlsplit

import yaml
from jsonschema import Draft202012Validator, FormatChecker

from auth_integration import ADMIN, READER, CHINESE, ROOT, free_port, require

MODULES = ("Books", "Readers", "Loans", "BusinessE2E")
LOGIN, LOGOUT, HEALTH = "/api/auth/login", "/api/auth/logout", "/api/health"


class BusinessRun:
    def __init__(self, args):
        self.args = args
        self.inputs = json.load(sys.stdin)
        require(set(self.inputs) == {ADMIN, READER, CHINESE}, "private input keys")
        self.db = "LibrarySystem_Test_" + args.module
        self.fixture = "business-" + args.module.lower()
        self.build = ROOT / args.build
        self.bin = self.build / "bin" / args.configuration
        self.folder = ROOT / "build/verification/swarm" / args.module / args.configuration / (
            args.suite + "_" + uuid.uuid4().hex[:10])
        self.folder.mkdir(parents=True)
        self.config = self.folder / "server.json"
        self.port = free_port()
        self.settings = json.loads((ROOT / "config/integration.example.json").read_text(encoding="utf8"))
        require(self.settings["database"]["server"] == r".\SQLEXPRESS", "only local SQL allowed")
        self.settings["database"]["name"] = self.db
        self.settings["http"]["port"] = self.port
        self.config.write_text(json.dumps(self.settings), encoding="utf8")
        self.server = None
        self.starts = self.groups = 0
        self.events, self.checks = [], {}
        self.spec = yaml.safe_load((ROOT / "docs/04_interfaces/openapi.yaml").read_text(encoding="utf8"))
        self.log("Artifacts " + self.folder.relative_to(ROOT).as_posix())
        require(self.sql("SELECT N'试验，馆藏📚'") == "试验，馆藏📚", "Unicode SQL input/output")
        self.log(self.db + " " + self.sql("SELECT CONCAT(DB_NAME(),':',COUNT(*)) FROM sys.tables"))

    def log(self, text):
        require(all(v not in text for v in self.inputs.values()), "unsafe log")
        print(text, flush=True)
        with (self.folder / "results.txt").open("a", encoding="utf8") as file:
            print(text, file=file)

    def passed(self, text):
        self.groups += 1
        self.log("PASS " + text)

    @property
    def guard(self):
        require(self.args.module in MODULES and self.db == "LibrarySystem_Test_" + self.args.module,
                "business fixture only")
        return f"""SET NOCOUNT ON; SET XACT_ABORT ON; SET QUOTED_IDENTIFIER ON; SET ARITHABORT ON;
        IF DB_NAME()<>N'{self.db}' OR NOT EXISTS (SELECT 1 FROM sys.extended_properties
            WHERE class=0 AND name=N'LibrarySystemSchema' AND CONVERT(nvarchar(32),value)='round2b')
            OR NOT EXISTS (SELECT 1 FROM sys.extended_properties WHERE class=0 AND
            name=N'LibrarySystemFixture' AND CONVERT(nvarchar(32),value)=N'{self.fixture}')
            OR ISNULL(COL_LENGTH('dbo.Accounts','AccountVersion'),0)<>8
            THROW 51500,'Unrecognized business fixture',1;"""

    def sql(self, statement, *, timeout=25):
        # SQL input remains on a private pipe. No diagnostic with parameter values is printed.
        # sqlcmd 的标准输入在部分 Windows 主机会忽略 -f i:65001 并按系统代码页读取。
        # 将单批语句作为 UTF-16LE 字节放入只含 ASCII 的管道，禁止 sqlcmd 解释脚本命令。
        binary = statement.encode("utf-16-le").hex()
        batch = (self.guard + "\nDECLARE @stmt nvarchar(max)=CONVERT(nvarchar(max),0x" + binary +
                 "); EXEC sys.sp_executesql @stmt;\nGO\n")
        result = subprocess.run(["sqlcmd", "-S", r".\SQLEXPRESS", "-E", "-C", "-b", "-d", self.db,
                                 "-W", "-h", "-1", "-w", "65535", "-f", "65001"],
                                input=batch.encode("ascii"),
                                capture_output=True, timeout=timeout)
        if result.returncode:
            codes = re.findall(r"(?:Msg|消息)\s*(\d+)", (result.stdout + result.stderr).decode("utf8", "replace"))
            raise AssertionError("SQL guard or statement failed " + str(codes))
        return result.stdout.decode("utf-8-sig").strip()

    def initialize(self):
        before = self.sql("""SELECT CONCAT(COUNT(*),':',SUM(CONVERT(int,IsEnabled)),':',COUNT(PasswordHash))
                             FROM dbo.Accounts WHERE AccountID BETWEEN 1 AND 5""")
        require(before in {"5:0:0", "5:3:3"}, "partial activation")
        for name in (ADMIN, READER, CHINESE):
            action = ["--initialize-admin"] if name == ADMIN else ["--initialize-reader", name]
            for expected in ([0, 5] if before == "5:0:0" else [5]):
                result = subprocess.run([self.bin / "LibraryServer.exe", "--config", self.config, *action],
                                        input=self.inputs[name].encode(), capture_output=True, timeout=30)
                require(result.returncode == expected, f"local activation exit={result.returncode}")
                require(self.inputs[name].encode() not in result.stdout + result.stderr, "secret echoed")
        self.passed("guarded account initialization and replay denial")

    def start(self, binary=None, *, bad=False):
        require(self.server is None, "overlapping server")
        self.starts += 1
        config = self.config
        if bad:
            settings = json.loads(self.config.read_text(encoding="utf8"))
            settings["database"]["name"] = "LibrarySystem_Missing_" + uuid.uuid4().hex
            config = self.folder / "missing.json"
            config.write_text(json.dumps(settings), encoding="utf8")
        with (self.folder / f"server_{self.starts}.txt").open("wb") as log:
            self.server = subprocess.Popen([binary or self.bin / "LibraryServer.exe", "--config", config],
                stdin=subprocess.PIPE, stdout=log, stderr=subprocess.STDOUT,
                creationflags=subprocess.CREATE_NO_WINDOW)
        end = time.monotonic() + 18
        while time.monotonic() < end:
            require(self.server.poll() is None, "server exited during startup")
            try:
                self.call("GET", HEALTH, 503 if bad else 200)
                require(self.server.poll() is None, "server failed to own port")
                return
            except (ConnectionRefusedError, ConnectionResetError):
                time.sleep(.07)
        raise AssertionError("server never listened")

    def stop(self):
        if self.server is not None:
            self.server.stdin.close()
            if self.server.poll() is None:
                self.server.terminate()
            self.server.wait(timeout=10)
            self.server = None

    def validate(self, method, path, status, data):
        route = urlsplit(path).path
        matches = [(pattern, verbs[method.lower()]) for pattern, verbs in self.spec["paths"].items()
                   if method.lower() in verbs and re.fullmatch(re.sub(r"\{[^}]+\}", "[^/]+", pattern), route)]
        if not matches:
            require(status == 404 and data["error"]["code"] == "NOT_FOUND", "undocumented route")
            return
        pattern, spec = matches[0]
        key = (method, pattern, str(status))
        if key not in self.checks:
            require(str(status) in spec["responses"], "undocumented status " + str(key))
            response = spec["responses"][str(status)]
            if "$ref" in response:
                response = self.spec["components"]["responses"][response["$ref"].split("/")[-1]]
            schema = response["content"]["application/json"]["schema"]
            self.checks[key] = Draft202012Validator(
                {"components": self.spec["components"], "allOf": [schema]}, format_checker=FormatChecker())
        require(self.checks[key].is_valid(data), "invalid OpenAPI response " + str(key))
        self.events.append((spec["operationId"], status))

    def call(self, method, path, expected, body=None, *, key=None, code=None, chunked=False,
             content_type="application/json", headers=None, timeout=14):
        raw = body
        if body is not None and not isinstance(body, bytes):
            raw = json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode()
        fields = {"Connection": "close", "User-Agent": "LibrarySystem-QA"}
        if raw is not None and content_type:
            fields["Content-Type"] = content_type
        if key is not None:
            fields["Authorization"] = "Bearer " + key
        fields.update(headers or {})
        if chunked:
            raw = [raw[i:i+997] for i in range(0, len(raw), 997)]
        with contextlib.closing(http.client.HTTPConnection("127.0.0.1", self.port, timeout=timeout)) as client:
            client.request(method, path, body=raw, headers=fields, encode_chunked=chunked)
            reply = client.getresponse()
            route = urlsplit(path).path
            allowed = (expected,) if isinstance(expected, int) else expected
            require(reply.status in allowed, f"{method} {route} expected {expected} got {reply.status}")
            require(reply.version == 11 and reply.getheader("Content-Type", "").startswith("application/json")
                    and reply.getheader("Cache-Control") == "no-store", "response headers " + route)
            data = json.loads(reply.read())
        self.validate(method, path, reply.status, data)
        if code:
            require(data.get("error", {}).get("code") == code, "expected " + code + " at " + route)
        if reply.status >= 400:
            encoded = json.dumps(data, ensure_ascii=False)
            require(not any(x in encoded for x in ("ODBC", "SQLSTATE", self.db, *self.inputs.values())),
                    "sensitive error text")
        return data

    def login(self, name=ADMIN, value=None, expected=200):
        data = {"loginName": name}
        data["password"] = value if value is not None else self.inputs[name]
        result = self.call("POST", LOGIN, expected, data)
        return result["accessToken"] if expected == 200 else result

    def finish(self):
        paths = sorted({name for name, status in self.events if status in (200, 201)})
        (self.folder / "operations.json").write_text(json.dumps(self.events, indent=1), encoding="utf8")
        for path in self.folder.rglob("*.txt"):
            text = path.read_bytes()
            require(not any(v.encode() in text for v in self.inputs.values()) and
                    not re.search(rb"Bearer [a-zA-Z0-9_-]{25,}|argon2id\$|[a-zA-Z0-9_-]{43}", text),
                    "sensitive log")
        self.log(f"PASS groups={self.groups} requests={len(self.events)} response schemas={len(self.checks)}")
        self.log("Successful operations " + str(len(paths)) + " " + " ".join(paths))


def main(module, exercise):
    if not __debug__:
        raise SystemExit("Assertions required")
    parser = argparse.ArgumentParser()
    parser.add_argument("--module", choices=MODULES, required=True)
    parser.add_argument("--configuration", choices=["Release", "Debug"], required=True)
    parser.add_argument("--build", required=True)
    parser.add_argument("--suite", choices=["setup", "http", "gui", "review"], required=True)
    args = parser.parse_args()
    require(args.module == module or (module is None and args.suite == "setup"), "wrong module")
    try:
        run = BusinessRun(args)
        try:
            if args.suite == "setup":
                run.initialize()
            run.start()
            exercise(run)
        finally:
            run.stop()
        run.finish()
    except Exception as error:
        frames = traceback.extract_tb(error.__traceback__)
        print("FAILED", type(error).__name__, str(error) if isinstance(error, AssertionError) else "",
              [(Path(f.filename).name, f.lineno) for f in frames[-6:]], file=sys.stderr)
        sys.exit(1)


def check_setup(run):
    for name in (ADMIN, READER, CHINESE):
        key = run.login(name)
        run.call("GET", HEALTH, 200, key=key)
        run.call("POST", LOGOUT, 200, key=key)
    run.passed("ADMIN and two READER logins, authenticated health and logout")


if __name__ == "__main__":
    main(None, check_setup)
