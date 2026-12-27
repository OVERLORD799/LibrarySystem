"""REV-03 / E2E-H. Timing control only. Every forwarded response originates in LibraryServer."""
import copy
import http.client
import json
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from business_support import ADMIN, HEALTH, LOGIN, LOGOUT, READER, main, require

BOOK_GROUPS = "/api/book-categories"
READER_GROUPS = "/api/reader-categories"
LOOPBACK = "127.0.0.1"
HOP = {"host", "connection", "keep-alive", "transfer-encoding", "content-length", "accept-encoding",
       "proxy-authorization", "proxy-connection", "te", "trailer", "upgrade"}


class Relay(ThreadingHTTPServer):
    daemon_threads = False  # server_close joins the worker threads; every wait is bounded.

    def __init__(self, run, prefix, total):
        self.run = run
        self.prefix = prefix
        self.total = total
        self.pages = []
        self.events = []
        self.held = threading.Event()
        self.release = threading.Event()
        self.sent = threading.Event()
        self.failed = threading.Event()
        self.synchronized = []
        self.removed = None
        super().__init__((LOOPBACK, 0), Forward)

    def handle_error(self, request, client_address):
        # Do not dump request headers or tracebacks from the forwarding handler.
        self.failed.set()

    def observe(self, path, query, status, body):
        require(status == 200, "unexpected response during transitions")
        # Only parse the two category lists. Login and logout data are never inspected.
        if path in (LOGIN, LOGOUT):
            self.events.append(path)
        elif path == BOOK_GROUPS:
            values = json.loads(body)
            page, total = values["page"], values["total"]
            require(query == {"page": [str(page)], "pageSize": ["100"]} and values["pageSize"] == 100,
                    "expected paged book choices")
            self.pages.append((page, total))
            if len(self.pages) == 1:
                require(page == 1 and total == self.total and len(values["items"]) == 100, "initial option page")
                mine = next(item for item in values["items"] if item["categoryName"].startswith(self.prefix))
                identifier = mine["bookCategoryId"]
                require(type(identifier) is int and identifier > 0, "target ID")
                require(self.run.sql(f"""SELECT COUNT(*) FROM dbo.BookCategories WHERE BookCategoryID={identifier}
                    AND CategoryName LIKE N'{self.prefix}%'""") == "1", "expected own category in SQL")
                # Independently authenticated administrator. Do not borrow the driver's session.
                key = self.run.login(ADMIN)
                try:
                    expected = self.run.call("GET", f"{BOOK_GROUPS}/{identifier}", 200, key=key)
                    require(expected == mine, "category not owned by this test")
                    self.run.call("DELETE", f"{BOOK_GROUPS}/{identifier}", 200, key=key)
                    self.removed = identifier
                    require(self.run.sql("SELECT COUNT(*) FROM dbo.BookCategories") == str(total - 1),
                            "deleted exactly one option")
                finally:
                    self.run.call("POST", LOGOUT, 200, key=key)
        elif path == READER_GROUPS and not self.held.is_set():
            require(json.loads(body)["page"] == 1, "initial reader choices")
            now = self.total - 1
            require(self.pages == [(1, self.total), (2, now), (1, now), (2, now)],
                    "administrator did not retry the full category list")
            self.events.append("held")
            self.held.set()
            require(self.release.wait(15), "no reader-session release signal")
            return True
        return False

    def synchronize(self, event, output):
        del output
        if event == "held":
            require(not self.synchronized and self.held.wait(10), "actual old response not held")
            require(self.events == [LOGIN, "held"], "expected administrator before switching identity")
        elif event == "release":
            require(self.synchronized == ["held"] and self.events == [LOGIN, "held", LOGOUT, LOGIN],
                    "login/logout order changed while holding the old response")
            self.release.set()
            require(self.sent.wait(5), "old response not delivered to the local connection")
        else:
            raise AssertionError("unknown transition synchronization")
        self.synchronized.append(event)

    def verify(self):
        require(not self.failed.is_set(), "relay transport or observation failed")
        require(self.removed is not None and self.synchronized == ["held", "release"] and self.sent.is_set(),
                "incomplete transition sequence")
        now = self.total - 1
        require(self.pages == [(1, self.total), (2, now)] + [(1, now), (2, now)] * 2,
                "unexpected retry or reader page totals")
        require(self.events == [LOGIN, "held", LOGOUT, LOGIN, "sent", LOGOUT],
                "both identities must log out in sequence")
        self.run.log(f"REV-03 actual (page,total)={self.pages} deleted temporary ID {self.removed}")
        self.run.log("E2E-H old response held across successful logout and login, then forwarded")


class Forward(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    timeout = 10

    def log_message(self, *args):
        pass  # The loopback relay must not write any request logs.

    def send_error(self, *args, **kwargs):
        self.close_connection = True
        self.server.failed.set()

    def forward(self):
        self.close_connection = True
        request = urlsplit(self.path)
        require(not request.scheme and not request.netloc and self.path.startswith("/api/"),
                "only local API origin-form requests")
        require(self.command == "GET" or request.path in (LOGIN, LOGOUT), "unexpected relay action")
        require("Transfer-Encoding" not in self.headers, "fixed-length Qt requests required")
        size = int(self.headers.get("Content-Length", 0))
        require(0 <= size <= 16384, "unexpected relay request size")
        payload = self.rfile.read(size) if size else None
        headers = {k: v for k, v in self.headers.items() if k.lower() not in HOP}
        upstream = http.client.HTTPConnection(LOOPBACK, self.server.run.port, timeout=10)
        try:
            upstream.request(self.command, self.path, body=payload, headers=headers)
            response = upstream.getresponse()
            data = response.read()
        finally:
            upstream.close()
        held = self.server.observe(request.path, parse_qs(request.query), response.status, data)
        self.send_response_only(response.status, response.reason)
        for name, value in response.getheaders():
            if name.lower() not in HOP:
                self.send_header(name, value)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(data)
        self.wfile.flush()
        if held:
            self.server.events.append("sent")
            self.server.sent.set()

    do_GET = do_POST = forward


def check_transitions(run, driver):
    require(run.db == "LibrarySystem_Test_BusinessE2E" and run.fixture == "business-businesse2e",
            "isolated transition fixture required")
    initial = int(run.sql("SELECT COUNT(*) FROM dbo.BookCategories"))
    require(initial < 100, "first page must include an option owned by this test")
    prefix = "QA选项-" + uuid.uuid4().hex + "-"
    predicate = f"CategoryName LIKE N'{prefix}%'"
    require(run.sql(f"SELECT COUNT(*) FROM dbo.BookCategories WHERE {predicate}") == "0",
            "duplicate temporary prefix")
    run.sql(f"""BEGIN TRANSACTION;
        INSERT dbo.BookCategories(CategoryName) SELECT CONCAT(N'{prefix}',value) FROM GENERATE_SERIES(1,103);
        IF @@ROWCOUNT<>103 THROW 51984,'Temporary option count',1;
        COMMIT;""")
    try:
        total = int(run.sql("SELECT COUNT(*) FROM dbo.BookCategories"))
        require(total == initial + 103, "temporary options missing")
        with Relay(run, prefix, total) as relay:
            client_run = copy.copy(run)
            client_run.port = relay.server_port
            client_run.passed = run.passed  # driver and relay share one result counter.
            worker = threading.Thread(target=relay.serve_forever, args=(.05,))
            worker.start()
            try:
                driver(client_run, "transitions", inputs={"afterTotal": total - 1}, on_event=relay.synchronize)
            finally:
                relay.release.set()
                relay.shutdown()
                worker.join()
        relay.verify()
    finally:
        run.sql(f"""BEGIN TRANSACTION;
            DELETE dbo.BookCategories WHERE {predicate};
            IF @@ROWCOUNT NOT IN (102,103) THROW 51985,'Unexpected temporary rows',1;
            COMMIT;""")
        require(int(run.sql("SELECT COUNT(*) FROM dbo.BookCategories")) == initial,
                "temporary categories not restored")
    run.passed(f"REV-03 and E2E-H transitions, temporary options removed, restored total={initial}")


def exercise_relay(client, mode, *, inputs, on_event):
    """Transport-only self-test. Real HTTP client and server, no GUI assertions here."""
    require(mode == "transitions", "relay self-test mode")
    key = client.login()
    endpoint = BOOK_GROUPS + "?pageSize=100&page="
    totals = [client.call("GET", endpoint + str(n), 200, key=key)["total"] for n in (1, 2, 1, 2)]
    now = inputs["afterTotal"]
    require(totals == [now + 1, now, now, now], "forwarded page totals")
    with ThreadPoolExecutor(max_workers=1) as pool:
        old = pool.submit(client.call, "GET", READER_GROUPS + "?page=1&pageSize=100", 200, key=key)
        on_event("held", None)
        client.call("POST", LOGOUT, 200, key=key)
        second = client.login(READER)
        client.call("GET", HEALTH, 200, key=second)
        for page in (1, 2):
            fresh = client.call("GET", endpoint + str(page), 200, key=second)
            require(fresh["total"] == now, "reader category count after identity switch")
        require(client.call("GET", "/api/books", 200, key=second)["total"] > 0, "new reader book list")
        require(not old.done(), "old response delivered before release")
        on_event("release", None)
        require(old.result()["total"] > 0, "missing reader choices")
        client.call("GET", HEALTH, 200, key=second)
        client.call("POST", LOGOUT, 200, key=second)


if __name__ == "__main__":
    main("BusinessE2E", lambda run: check_transitions(run, exercise_relay))
