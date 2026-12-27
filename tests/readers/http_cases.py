"""FR-004/005. Exercise the real server, its SQL transactions and its in-memory sessions."""
import concurrent.futures
import contextlib
import secrets
import threading
import time
import uuid
from urllib.parse import urlencode

from business_support import ADMIN, HEALTH, LOGOUT, READER, main, require

CATEGORIES = "/api/reader-categories"
READERS = "/api/readers"
MISSING = 2147483647


def rules(name, limit=2, days=30):
    return {"categoryName": name, "maxBorrowCount": limit, "borrowPeriodDays": days}


def profile(number, category, name="吴文博", active=True):
    return {"readerNumber": number, "displayName": name, "readerCategoryId": category, "isActive": active}


def creation(data, value):
    body = data.copy()
    body["initialPassword"] = value
    return body


def account_state(run, rid):
    # Never return the hash or the rowversion. Verify the credential format inside SQL Server.
    return run.sql(f"""
        SELECT CONCAT(a.AccountID,':',a.RoleCode COLLATE DATABASE_DEFAULT,':',a.IsEnabled,':',r.ReaderNumber,':',a.LoginName,':',
               CASE WHEN CHARINDEX('argon2id',a.PasswordHash)=2 AND DATALENGTH(a.PasswordHash)=98 THEN 1 ELSE 0 END)
        FROM dbo.Readers r JOIN dbo.Accounts a ON a.ReaderID=r.ReaderID WHERE r.ReaderID={rid}""")


@contextlib.contextmanager
def temporary_trigger(run, table, operation, body):
    require(run.db == "LibrarySystem_Test_Readers", "reader fixture only")
    name = "TR_Readers_Test_" + uuid.uuid4().hex
    ddl = f"CREATE TRIGGER dbo.{name} ON dbo.{table} AFTER {operation} AS BEGIN SET NOCOUNT ON; {body} END"
    run.sql("EXEC(N'" + ddl.replace("'", "''") + "');")
    try:
        require(run.sql(f"SELECT COUNT(*) FROM sys.triggers WHERE name=N'{name}' AND is_disabled=0") == "1",
                "fault trigger not installed")
        yield
    finally:
        run.sql(f"DROP TRIGGER dbo.{name}")
        require(run.sql(f"SELECT COUNT(*) FROM sys.triggers WHERE name=N'{name}'") == "0",
                "temporary trigger remains")


def check_access(run, key, data, value):
    for route, payload, update in [(CATEGORIES, rules("仅权限探测"), rules("仅权限探测")),
                                   (READERS, creation(data, value), data)]:
        for method, suffix, body in [("GET", "", None), ("POST", "", payload), ("GET", f"/{MISSING}", None),
                                     ("PUT", f"/{MISSING}", update), ("DELETE", f"/{MISSING}", None)]:
            run.call(method, route + suffix, 401, body, code="UNAUTHENTICATED")
            run.call(method, route + suffix, 403, body, key=key, code="FORBIDDEN")
    run.passed("RDR-01 all ten operations deny anonymous / reader sessions before accessing the target")


def category_cases(run, call, prefix):
    for field in ("maxBorrowCount", "borrowPeriodDays"):
        for bad in [0, 32768, -1, 1.5, 1.0, True, "1", None, 2**64-1]:
            call("POST", CATEGORIES, 400, rules(prefix) | {field: bad}, code="INVALID_ARGUMENT")
    for bad in ["", " \t　", "😀" * 31, "x" * 61, "a\0b", 17]:
        call("POST", CATEGORIES, 400, rules(bad), code="INVALID_ARGUMENT")
    for raw in [b'{"categoryName":"a","categoryName":"b","maxBorrowCount":1,"borrowPeriodDays":1}',
                b'{"categoryName":"a","maxBorrowCount":1}', b'[]']:
        call("POST", CATEGORIES, 400, raw, code="INVALID_ARGUMENT")
    call("POST", CATEGORIES, 415, rules(prefix), content_type="text/plain", code="UNSUPPORTED_MEDIA_TYPE")
    call("POST", CATEGORIES, 413, b" " * 16385, chunked=True, code="PAYLOAD_TOO_LARGE")
    for uri in [CATEGORIES, READERS]:
        for suffix in ["?page=0", "?pageSize=101", "?page=1&page=1", "?keyword=%20", "?readerId=1",
                       "?keyword=" + "a" * 201, "/0", "/not-a-number", "/2147483648"]:
            call("GET", uri + suffix, 400, code="INVALID_ARGUMENT")
    run.passed("RDR-02 rule type/range, UTF-16, whitespace, duplicate keys, media, payload and paging boundaries")

    low = rules(prefix + "甲", 1, 1)
    high = rules(prefix + "乙", 32767, 32767)
    first = call("POST", CATEGORIES, 201, low)
    second = call("POST", CATEGORIES, 201, high)
    a, b = first["readerCategoryId"], second["readerCategoryId"]
    require(a < b and first == low | {"readerCategoryId": a} and second == high | {"readerCategoryId": b},
            "positive smallint limits not preserved")
    call("POST", CATEGORIES, 409, low, code="DUPLICATE")
    call("PUT", f"{CATEGORIES}/{a}", 409, high, code="DUPLICATE")
    call("PUT", f"{CATEGORIES}/{a}", 400, low | {"borrowPeriodDays": -1}, code="INVALID_ARGUMENT")
    require(call("GET", f"{CATEGORIES}/{a}", 200) == first, "failed edits changed category")
    for index, rows in [(1, [first]), (2, [second]), (MISSING, [])]:
        page = call("GET", CATEGORIES + "?" + urlencode({"keyword": "  " + prefix + "　", "page": index,
                                                         "pageSize": 1}), 200)
        require(page == {"page": index, "pageSize": 1, "total": 2, "items": rows}, "category paging")
    renamed = rules(prefix + "研究生", 7, 14)
    first = call("PUT", f"{CATEGORIES}/{a}", 200, renamed)
    require(first == renamed | {"readerCategoryId": a} and call("GET", f"{CATEGORIES}/{a}", 200) == first,
            "category update persisted")
    for verb, body in [("GET", None), ("PUT", low), ("DELETE", None)]:
        call(verb, f"{CATEGORIES}/{MISSING}", 404, body, code="NOT_FOUND")
    require(run.sql(f"""SELECT CategoryName FROM dbo.ReaderCategories WHERE ReaderCategoryID={a}
                        AND MaxBorrowCount=7 AND BorrowPeriodDays=14""") == renamed["categoryName"],
            "category SQL projection")
    run.passed("RDR-03 category creation, rename, duplicate, missing, rules 1/32767, paging and SQL readback")
    return first, second


def check_invalid(run, call, data, value):
    for field, bad_values in [
        ("readerNumber", [1, "", "　", "a" * 33, "😀" * 17, "a\0b"]),
        ("displayName", [None, 5, "　", "a" * 81, "😀" * 41]),
        ("readerCategoryId", [0, -1, 1.5, True, "2", MISSING + 1]),
        ("isActive", [1, "true", None]),
        ("initialPassword", [None, 12, ""]),
        ("role", ["ADMIN"]), ("loginName", ["demo.admin"]), ("readerId", [1]), ("isEnabled", [True])
    ]:
        for bad in bad_values:
            call("POST", READERS, 400, creation(data, value) | {field: bad}, code="INVALID_ARGUMENT")
    call("POST", READERS, 400, data, code="INVALID_ARGUMENT")
    call("POST", READERS, 404, creation(data | {"readerCategoryId": MISSING}, value), code="NOT_FOUND")
    call("POST", READERS, 409, creation(data | {"readerNumber": ADMIN}, value), code="DUPLICATE_LOGIN_NAME")
    for suffix in ["?readerCategoryId=0", "?isActive=1", "?isActive=False", "?isActive="]:
        call("GET", READERS + suffix, 400, code="INVALID_ARGUMENT")
    for verb, body in [("GET", None), ("PUT", data), ("DELETE", None)]:
        call(verb, f"{READERS}/{MISSING}", 404, body, code="NOT_FOUND")
    require(run.sql(f"SELECT COUNT(*) FROM dbo.Readers WHERE ReaderNumber IN (N'{ADMIN}',N'{data['readerNumber']}')")
            == "0", "invalid profiles leaked")
    run.passed("RDR-04 untrusted fields, type, length, target and login conflicts before password derivation")


def create_race(run, call, data, value):
    # A second-table error must roll back the already inserted profile. Require the injected diagnostic.
    number = data["readerNumber"]
    with temporary_trigger(run, "Accounts", "INSERT", f"""
        IF EXISTS(SELECT 1 FROM inserted a JOIN dbo.Readers r ON r.ReaderID=a.ReaderID
                  WHERE a.LoginName=N'{number}' AND r.ReaderNumber=N'{number}')
            THROW 51611,'Reader test, account after insert',1;"""):
        call("POST", READERS, 500, creation(data, value), code="INTERNAL_ERROR")
    require("native=51611" in (run.folder / "server_1.txt").read_text(encoding="utf8"), "insert fault not observed")
    require(run.sql(f"""SELECT (SELECT COUNT(*) FROM dbo.Readers WHERE ReaderNumber=N'{number}')
                              +(SELECT COUNT(*) FROM dbo.Accounts WHERE LoginName=N'{number}')""") == "0",
            "partial account creation")
    run.passed("RDR-05 injected SQL 51611 after both inserts, HTTP 500 and both rows absent")

    start = threading.Barrier(2)
    def create_once():
        start.wait(timeout=10)
        return call("POST", READERS, (201, 409), creation(data, value))

    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        attempts = [pool.submit(create_once) for _ in range(2)]
        results = [item.result() for item in attempts]
    created = [row for row in results if "readerId" in row]
    require(len(created) == 1 and [row["error"]["code"] for row in results if "error" in row] == ["DUPLICATE"],
            "concurrent registration must have one winner")
    require(run.sql(f"""SELECT CONCAT((SELECT COUNT(*) FROM dbo.Readers WHERE ReaderNumber=N'{number}'),':',
                                      (SELECT COUNT(*) FROM dbo.Accounts WHERE LoginName=N'{number}'))""") == "1:1",
            "duplicate account or reader")
    call("POST", READERS, 409, creation(data, value), code="DUPLICATE")
    run.passed("RDR-06 simultaneous registration requests for one number, one 201 / one 409, SQL 1:1")
    return created[0]


def change_profile(run, call, one, two, data, value, created):
    number = data["readerNumber"]
    rid = created["readerId"]
    path = f"{READERS}/{rid}"
    require(created == data | {"readerId": rid, "currentReaderCategoryName": one["categoryName"], "loginName": number}
            and call("GET", path, 200) == created, "profile or category mismatch")
    state = account_state(run, rid)
    aid = int(state.split(":")[0])
    require(state == f"{aid}:READER:1:{number}:{number}:1", "account link or hash")
    old = run.login(number, value)
    other = run.login(number, value)
    run.login(number, value.strip(), expected=401)
    call("DELETE", f"{CATEGORIES}/{one['readerCategoryId']}", 409, code="IN_USE")
    for invalid in [creation(data, value), data | {"role": "ADMIN"}, data | {"loginName": number},
                    data | {"readerId": rid}, data | {"isEnabled": False}]:
        call("PUT", path, 400, invalid, code="INVALID_ARGUMENT")
    call("PUT", path, 404, data | {"readerCategoryId": MISSING}, code="NOT_FOUND")
    call("PUT", path, 409, data | {"readerNumber": READER}, code="DUPLICATE")
    call("PUT", path, 409, data | {"readerNumber": ADMIN, "displayName": "必须回滚"}, code="DUPLICATE_LOGIN_NAME")
    require(call("GET", path, 200) == created and account_state(run, rid) == state, "rename conflict leaked changes")
    run.call("GET", HEALTH, 200, key=old)
    run.passed("RDR-07 bound READER, untrimmed password, category reference, protected fields, rename rollback")

    with temporary_trigger(run, "Accounts", "UPDATE", f"""
        IF EXISTS(SELECT 1 FROM inserted i JOIN deleted d ON i.AccountID=d.AccountID WHERE i.ReaderID={rid}
            AND (i.ReaderID<>d.ReaderID OR i.RoleCode<>d.RoleCode OR i.IsEnabled<>d.IsEnabled
                 OR CONVERT(varbinary(255),i.PasswordHash)<>CONVERT(varbinary(255),d.PasswordHash)))
            THROW 51612,'Unexpected account mutation',1;"""):
        changed = profile(number, two["readerCategoryId"], "陈明%_汇[甲]", False)
        returned = call("PUT", path, 200, changed)
        require(returned == changed | {"readerId": rid, "currentReaderCategoryName": two["categoryName"],
                                       "loginName": number}, "editing ordinary profile")
        require(account_state(run, rid) == state, "IsActive affected account login")
        run.call("GET", HEALTH, 200, key=old)
        current = run.login(number, value)
        for term in ("陈明%_汇[甲]", number):
            page = call("GET", READERS + "?" + urlencode({"keyword": term, "readerCategoryId": two["readerCategoryId"],
                                                           "isActive": "false"}), 200)
            require(page == {"page": 1, "pageSize": 20, "total": 1, "items": [returned]}, "profile filters")
        require(call("GET", READERS + "?keyword=" + number + "&isActive=true", 200)["total"] == 0, "active filter")
        require(call("GET", READERS + f"?page={MISSING}&pageSize=100&keyword=" + number, 200)
                == {"page": MISSING, "pageSize": 100, "total": 1, "items": []}, "bigint offset")
        run.passed("RDR-08 ordinary edits preserve sessions, inactive can log in, Chinese/literal search and filters")

        renamed = number + "新"
        result = call("PUT", path, 200, changed | {"readerNumber": renamed})
        require(result == returned | {"readerNumber": renamed, "loginName": renamed}
                and account_state(run, rid) == f"{aid}:READER:1:{renamed}:{renamed}:1", "rename changed identity")
    # Logout checks the in-memory registry directly. Health also performs the database version check.
    run.call("POST", LOGOUT, 401, key=old, code="UNAUTHENTICATED")
    for key in (other, current):
        run.call("GET", HEALTH, 401, key=key, code="UNAUTHENTICATED")
    run.login(number, value, expected=401)
    key = run.login(renamed, value)
    run.passed("RDR-09 ID and credential unchanged, old name and all three old sessions revoked, new name works")
    return result, aid, key


def delete_race(run, call, updated, aid, value, key):
    rid = updated["readerId"]
    path = f"{READERS}/{rid}"
    with temporary_trigger(run, "Readers", "DELETE", f"""
        IF EXISTS(SELECT 1 FROM deleted WHERE ReaderID={rid})
           AND NOT EXISTS(SELECT 1 FROM dbo.Accounts WHERE AccountID={aid})
            THROW 51613,'Reader test, profile after delete',1;"""):
        call("DELETE", path, 500, code="INTERNAL_ERROR")
    require("native=51613" in (run.folder / "server_1.txt").read_text(encoding="utf8"), "delete fault not observed")
    require(call("GET", path, 200) == updated and account_state(run, rid).startswith(f"{aid}:READER:1:"),
            "partial deletion")
    run.call("GET", HEALTH, 200, key=key)
    run.passed("RDR-10 SQL 51613 after both deletes, HTTP 500, account/profile restored, session retained")

    # Hold the same primary key that the production transaction requests. Release only after two
    # real service connections are observed waiting on the lock, with a deadline for failed runs.
    marker = uuid.uuid4().hex
    blocker = f"""
        BEGIN TRANSACTION;
        DECLARE @id int, @waiting int=0, @end datetime2=DATEADD(second,8,SYSUTCDATETIME());
        SELECT @id=ReaderID FROM dbo.Readers WITH(UPDLOCK,HOLDLOCK,INDEX(PK_Readers)) WHERE ReaderID={rid};
        IF @id IS NULL THROW 51614,'Missing reader',1;
        DECLARE @ready int;
        EXEC @ready=sys.sp_getapplock @Resource=N'reader_{marker}', @LockMode='Exclusive',
            @LockOwner='Transaction', @LockTimeout=0;
        IF @ready<0 THROW 51615,'Could not mark lock readiness',1;
        WHILE SYSUTCDATETIME()<@end AND @waiting<2
        BEGIN
            SELECT @waiting=COUNT(DISTINCT r.session_id)
            FROM sys.dm_exec_requests r JOIN sys.dm_exec_sessions s ON s.session_id=r.session_id
            WHERE r.database_id=DB_ID() AND r.wait_type LIKE 'LCK[_]%' AND s.program_name=N'LibrarySystem.Server'
              AND (r.blocking_session_id=@@SPID OR r.blocking_session_id IN
                  (SELECT session_id FROM sys.dm_exec_requests WHERE blocking_session_id=@@SPID));
            IF @waiting<2 WAITFOR DELAY '00:00:00.050';
        END
        ROLLBACK;
        SELECT @waiting;
    """
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        gate = pool.submit(run.sql, blocker)
        while not gate.done():
            if run.sql(f"SELECT APPLOCK_TEST('public',N'reader_{marker}','Exclusive','Session')") == "0":
                break
            time.sleep(.04)
        if gate.done():
            raise AssertionError("lock gate closed before requests, observed " + gate.result())
        attempts = [pool.submit(call, "DELETE", path, (200, 404)) for _ in range(2)]
        waiting = gate.result()
        results = [item.result() for item in attempts]
    require(waiting == "2", "both delete connections must wait on the reader row")
    require(results.count({"ok": True}) == 1 and [item["error"]["code"] for item in results if "error" in item]
            == ["NOT_FOUND"], "double delete result")
    require(run.sql(f"""SELECT (SELECT COUNT(*) FROM dbo.Readers WHERE ReaderID={rid})
                               +(SELECT COUNT(*) FROM dbo.Accounts WHERE ReaderID={rid} OR AccountID={aid})""") == "0",
            "orphan remaining after delete")
    call("GET", path, 404, code="NOT_FOUND")
    run.call("POST", LOGOUT, 401, key=key, code="UNAUTHENTICATED")
    run.login(updated["readerNumber"], value, expected=401)
    run.passed("RDR-11 two HTTP DELETEs observed in SQL LCK wait, 200/404, no orphan, session and login rejected")


def exercise(run):
    require(run.db == "LibrarySystem_Test_Readers", "wrong database")
    admin = run.login()
    reader = run.login(READER)
    def call(*args, **kwargs):
        return run.call(*args, key=admin, **kwargs)

    suffix = uuid.uuid4().hex[:12]
    name = "研修班" + suffix
    number = "000" + suffix
    value = "  " + secrets.token_urlsafe(24) + "学  "
    check_access(run, reader, profile(number, 1), value)
    first, second = category_cases(run, call, name)
    data = profile(number, first["readerCategoryId"])
    check_invalid(run, call, data, value)
    created = create_race(run, call, data, value)
    updated, aid, key = change_profile(run, call, first, second, data, value, created)
    delete_race(run, call, updated, aid, value, key)
    for category in [first, second]:
        route = f"{CATEGORIES}/{category['readerCategoryId']}"
        require(call("DELETE", route, 200) == {"ok": True}, "category delete")
        call("GET", route, 404, code="NOT_FOUND")
    for rid, state in [(1, "BORROWED"), (2, "CANCELLED"), (3, "RETURNED")]:
        require(int(run.sql(f"SELECT COUNT(*) FROM dbo.Loans WHERE ReaderID={rid} AND LoanStatus='{state}'")) > 0,
                "missing seed loan history")
        if state != "BORROWED":
            require(run.sql(f"SELECT COUNT(*) FROM dbo.Loans WHERE ReaderID={rid} AND LoanStatus<>'{state}'") == "0",
                    "expected only terminal history")
        before = account_state(run, rid)
        call("DELETE", f"{READERS}/{rid}", 409, code="IN_USE")
        require(before and account_state(run, rid) == before, "seed account not preserved")
    require(run.sql("""SELECT COUNT(*) FROM dbo.Readers r FULL JOIN dbo.Accounts a ON r.ReaderID=a.ReaderID
                        WHERE (a.RoleCode='READER' OR a.AccountID IS NULL)
                        AND (a.AccountID IS NULL OR r.ReaderID IS NULL OR a.LoginName<>r.ReaderNumber)""") == "0",
            "inconsistent reader/account after suite")
    run.call("GET", HEALTH, 200, key=reader)
    for active in [reader, admin]:
        run.call("POST", LOGOUT, 200, key=active)
    require(value.encode() not in (run.folder / "server_1.txt").read_bytes(), "private input echoed")
    run.passed("RDR-12 BORROWED, solely CANCELLED and solely RETURNED protected; category removal and final SQL links")


if __name__ == "__main__":
    main("Readers", exercise)
