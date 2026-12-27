"""认证传输边界、数据库副作用与时序验证，所有断言都在真实回环 HTTP 上执行。"""
import concurrent.futures
import contextlib
import http.client
import json
import secrets
import statistics
import time

LOGIN, LOGOUT, HEALTH = "/api/auth/login", "/api/auth/logout", "/api/health"
ADMIN, READER, CHINESE = "demo.admin", "0001", "读者乙"


def check(condition, name):
    if not condition:
        raise AssertionError(name)


def credentials(name, value):
    data = {"loginName": name}
    data["password"] = value
    return data


def invalid_requests(run):
    value = secrets.token_urlsafe()
    for obj in (b'{"loginName":null,"password":" "}', b"", b"{", b"[]", b"0", b"null", b'{"x":"\xff"}', b'{"a":{}}', {},
                {"loginName": ADMIN}, {"password": None}, credentials(ADMIN, ""),
                credentials("", value), credentials(" \t", value), credentials("　", value),
                credentials("书"*65, value), credentials("📚"*33, value), credentials(None, value),
                credentials(1, value), credentials(ADMIN, 2), credentials(ADMIN, False),
                credentials(ADMIN, []), credentials(ADMIN, {}),
                b'{"loginName":"a","loginName":"b","password":null}',
                b"["*1024 + b"]"*1024):
        run.call(LOGIN, 400, obj, code="INVALID_ARGUMENT")
    for key, role in (("role", "ADMIN"), ("readerId", 1), ("accountId", 1), ("unexpected", 0)):
        run.call(LOGIN, 400, {**credentials(READER, run.inputs[READER]), key: role}, code="INVALID_ARGUMENT")
    original = credentials(ADMIN, run.inputs[ADMIN])
    valid = json.dumps(original).encode()
    run.call(LOGIN, 400, b'{"loginName":"other",' + valid[1:])
    run.call(LOGIN, 400, valid + b"\x00")
    run.call(LOGIN + "?role=ADMIN", 400, original)
    run.call(HEALTH + "?x=1", 400)
    for media in ("text/plain", "application/jsonp", "application/json; charset=latin1",
                  "application/json; charset = latin1", "application/json; charset=utf-8; charset=utf-8", None):
        run.call(LOGIN, 415, original, content_type=media, code="UNSUPPORTED_MEDIA_TYPE")
    allowed = run.call(LOGIN, 200, original, content_type='Application/JSON; Charset = "UTF-8"')
    run.call(LOGOUT, 200, key=allowed["accessToken"])
    run.passed("400 invalid JSON, empty/type/Unicode limits, duplicate/extra identity and 415 MIME checks")
    errors = [run.call(LOGIN, 401, credentials(name, supplied), code="UNAUTHENTICATED")
              for name, supplied in ((ADMIN, value), ("unlisted", value), ("R003", value),
                                     ("R004", value), (CHINESE, run.inputs[CHINESE].strip()),
                                     ("O'Neil", value), (ADMIN + " ", run.inputs[ADMIN]))]
    check(all(item == errors[0] for item in errors), "credential failure enumeration")
    run.passed("API-04 disabled/unknown/wrong password identical; exact spaces and Unicode")
    for header in (None, "Basic ignored", "Bearer", "Bearer short", "Bearer " + secrets.token_urlsafe(32),
                   "Bearer  " + secrets.token_urlsafe(32), "Bearer " + "!"*43):
        run.call(LOGOUT, 401, authorization=header, code="UNAUTHENTICATED")
    key = run.login()
    run.call(LOGOUT, 400, b"{}", key=key)
    with contextlib.closing(http.client.HTTPConnection("127.0.0.1", run.port, timeout=10)) as client:
        client.putrequest("POST", LOGOUT)
        client.putheader("Content-Length", "0")
        client.putheader("Authorization", "Bearer " + key)
        client.putheader("Authorization", "Bearer " + key)
        client.endheaders()
        response = client.getresponse()
        check(response.status == 401, "repeated authorization")
        run.validate(LOGOUT, "POST", 401, json.loads(response.read()))
        run.events.append(("POST", LOGOUT, 401))
    run.call(LOGOUT, 200, key=key)
    run.passed("API-06 missing, invalid, duplicate and unknown bearer rejected")


def limits(run):
    valid = json.dumps(credentials(READER, run.inputs[READER])).encode()
    for chunked in (False, True):
        for size in (16383, 16384):
            data = run.call(LOGIN, 200, valid.ljust(size), chunked=chunked)
            run.call(LOGOUT, 200, key=data["accessToken"])
        for path in (LOGIN, LOGOUT, HEALTH):
            run.call(path, 413, valid.ljust(16385), chunked=chunked, code="PAYLOAD_TOO_LARGE")
        run.passed(("chunked" if chunked else "Content-Length") + " 16383/16384 accepted, all three reject 16385")
    # 声明超限时不需要先发出大正文。
    with contextlib.closing(http.client.HTTPConnection("127.0.0.1", run.port, timeout=5)) as client:
        client.putrequest("POST", LOGIN)
        client.putheader("Content-Type", "application/json")
        client.putheader("Content-Length", "655360")
        client.putheader("Connection", "close")
        client.endheaders()
        response = client.getresponse()
        check(response.status == 413, "declared body budget")
        run.validate(LOGIN, "POST", 413, json.loads(response.read()))
        run.events.append(("POST", LOGIN, 413))
    run.call("/api/books", 401, method="GET", code="UNAUTHENTICATED")
    run.call("/api/copies/batch", 401, {}, code="UNAUTHENTICATED")
    run.call("/api/auth/register", 404, {})
    run.passed("early 413, no registration, catalog and bulk require a session")


def account_changes(run):
    before = run.state()
    result = run.sql("""BEGIN TRY
        BEGIN TRANSACTION;
        UPDATE dbo.Readers SET ReaderNumber=N'demo.admin' WHERE ReaderID=1;
        IF @@ROWCOUNT<>1 THROW 51501,'Reader missing',1;
        UPDATE dbo.Accounts SET LoginName=N'demo.admin' WHERE ReaderID=1;
        THROW 51502,'Unexpected success',1;
    END TRY
    BEGIN CATCH
        IF XACT_STATE()<>0 ROLLBACK TRANSACTION;
        IF ERROR_NUMBER() NOT IN (2601,2627) OR CHARINDEX('UQ_Accounts_Login',ERROR_MESSAGE())=0 THROW;
        SELECT ReaderNumber FROM dbo.Readers WHERE ReaderID=1;
    END CATCH;""", write=True)
    check(result == READER and run.state() == before, "login conflict rollback")
    run.passed("P2-02 login uniqueness and both rows rollback")
    keys = [run.login(READER), run.login(READER)]
    try:
        run.sql("""UPDATE dbo.Accounts SET IsEnabled=0 WHERE ReaderID=1 AND IsEnabled=1
            AND LoginName=N'0001' AND PasswordHash IS NOT NULL;
            IF @@ROWCOUNT<>1 THROW 51503,'Unexpected account',1;""", write=True)
        run.call(HEALTH, 401, key=keys[0])
        run.login(READER, 401)
    finally:
        run.sql("""UPDATE dbo.Accounts SET IsEnabled=1 WHERE ReaderID=1 AND IsEnabled=0
            AND LoginName=N'0001' AND PasswordHash IS NOT NULL;
            IF @@ROWCOUNT<>1 THROW 51504,'Cannot restore account',1;""", write=True)
    new = run.login(READER)
    for key in keys:
        run.call(HEALTH, 401, key=key)
        run.call(LOGOUT, 401, key=key)
    run.call(LOGOUT, 200, key=new)
    run.passed("API-05 observed and unobserved disable/enable invalidates all prior tokens")
    # 仅在专用集成样例上演练 SQL，非 R4 资料维护路由。退出时按精确条件恢复。
    key = run.login(READER)

    def rename(old, replacement):
        check({old, replacement} == {"0001", "R2B-临时编号"}, "name fixture")
        run.sql(f"""BEGIN TRANSACTION;
            UPDATE dbo.Readers SET ReaderNumber=N'{replacement}' WHERE ReaderID=1 AND ReaderNumber=N'{old}';
            IF @@ROWCOUNT<>1 THROW 51505,'Reader mismatch',1;
            UPDATE dbo.Accounts SET LoginName=N'{replacement}' WHERE ReaderID=1 AND LoginName=N'{old}';
            IF @@ROWCOUNT<>1 THROW 51506,'Account mismatch',1;
            COMMIT TRANSACTION;""", write=True)
    rename(READER, "R2B-临时编号")
    try:
        run.login(READER, 401)
        current = run.call(LOGIN, 200, credentials("R2B-临时编号", run.inputs[READER]))
        check(current["readerId"] == 1, "ReaderID changed")
    finally:
        rename("R2B-临时编号", READER)
    run.call(HEALTH, 401, key=key)
    run.call(HEALTH, 401, key=current["accessToken"])
    run.call(LOGOUT, 200, key=run.login(READER))
    run.passed("P2-02 rename and restore preserve password and ReaderID, revoke both generations")


def timings(run):
    def timed_login(_):
        start = time.perf_counter()
        key = run.login(ADMIN)
        return key, round(1000 * (time.perf_counter() - start), 1)
    serial = [timed_login(i) for i in range(6)]
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as workers:
        start = time.perf_counter()
        parallel = list(workers.map(timed_login, range(4)))
        wall = round(1000 * (time.perf_counter() - start), 1)
    keys = [key for key, ms in serial + parallel]
    check(len(set(keys)) == 10, "non-unique sessions")
    for key in keys:
        run.call(LOGOUT, 200, key=key)
    serial_times = [ms for key, ms in serial]
    run.passed(f"10 distinct logins serial ms={serial_times} median={statistics.median(serial_times):.1f} "
               f"parallel4 ms={[ms for key, ms in parallel]} wall={wall}")
    # 在本机隔离库中等待所有查询返回后检查句柄释放。
    sessions = run.sql("""SELECT COUNT(*) FROM sys.dm_exec_sessions WHERE database_id=DB_ID()
                          AND is_user_process=1 AND session_id<>@@SPID
                          AND program_name=N'LibrarySystem.Server'""")
    check(sessions == "0", "unreleased ODBC connections")
    run.passed("ODBC connections released")


def unavailable_during_session(run):
    # 同一服务进程内制造对已登录账户的复核超时。第三连接确认实际锁等待和 APP，再检查释放。
    key = run.login(READER)
    observer = run.login(READER)
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        holder = pool.submit(run.sql, """BEGIN TRANSACTION;
            SELECT AccountID FROM dbo.Accounts WITH (TABLOCKX,HOLDLOCK) WHERE ReaderID=1;
            WAITFOR DELAY '00:00:07'; ROLLBACK TRANSACTION;""", write=True)
        deadline = time.monotonic() + 2.5
        while time.monotonic() < deadline:
            if run.sql("""SELECT COUNT(DISTINCT request_session_id) FROM sys.dm_tran_locks
                    WHERE resource_database_id=DB_ID() AND resource_type='OBJECT'
                    AND resource_associated_entity_id=OBJECT_ID('dbo.Accounts')
                    AND request_mode='X' AND request_status='GRANT'""") == "1":
                break
        else:
            raise AssertionError("account lock was not acquired")
        request = pool.submit(run.call, HEALTH, 503, key=observer, code="DB_UNAVAILABLE")
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            if run.sql("""SELECT COUNT(*) FROM sys.dm_exec_requests r
                    JOIN sys.dm_exec_sessions s ON s.session_id=r.session_id
                    WHERE r.database_id=DB_ID() AND s.program_name=N'LibrarySystem.Server'
                    AND wait_type LIKE 'LCK[_]%' AND blocking_session_id>0""") == "1":
                break
        else:
            raise AssertionError("ODBC request was not observed")
        # 账户表仍持有排他锁。三次真实注销竞争同一令牌，只能一次成功。
        def logout_once():
            with contextlib.closing(http.client.HTTPConnection("127.0.0.1", run.port, timeout=5)) as client:
                client.request("POST", LOGOUT, headers={"Authorization": "Bearer " + key})
                reply = client.getresponse()
                data = json.loads(reply.read())
                run.validate(LOGOUT, "POST", reply.status, data)
                check(data == {"ok": True} if reply.status == 200 else
                      data["error"]["code"] == "UNAUTHENTICATED", "logout response")
                run.events.append(("POST", LOGOUT, reply.status))
                return reply.status

        attempts = [pool.submit(logout_once) for _ in range(3)]
        check(sorted(f.result() for f in attempts) == [200, 401, 401], "one successful logout")
        check(not holder.done(), "logout waited for database recovery")
        request.result()
        holder.result()
    run.call(HEALTH, 401, key=key)
    run.call(LOGOUT, 401, key=key)
    run.call(HEALTH, 200, key=observer)
    run.call(LOGOUT, 200, key=observer)
    run.passed("IT-12 observed ODBC lock timeout, protected 503, concurrent logout 200/401/401, no revival")


def exercise(run):
    invalid_requests(run)
    limits(run)
    account_changes(run)
    unavailable_during_session(run)
    timings(run)
    old = run.login()
    run.stop()
    run.start()
    run.call(LOGOUT, 401, key=old)
    run.call(HEALTH, 401, key=old)
    run.passed("IT-01 restart invalidates previous session")
    run.stop()
    run.start(bad=True)
    run.call(HEALTH, 503, code="DB_UNAVAILABLE")
    run.call(LOGIN, 503, credentials(ADMIN, run.inputs[ADMIN]), code="DB_UNAVAILABLE")
    run.passed("missing SQL database fails closed")
    run.stop()
    run.start(clock=True)
    data = credentials(ADMIN, run.inputs[ADMIN])
    first = run.call(LOGIN, 200, data)["accessToken"]
    second = run.call(LOGIN, 200, data)["accessToken"]
    run.set_mode("almost")
    run.call(HEALTH, 200, key=first)
    run.set_mode("exact")
    run.call(LOGOUT, 401, key=first)
    run.set_mode("expired")
    run.call(HEALTH, 401, key=second)
    from e2e.session_clock import verify_expiration
    verify_expiration(run)
    run.set_mode("failure")
    run.call(LOGIN, 500, data, code="INTERNAL_ERROR")
    run.passed("test clock +7199999/+7200000/+7200001 ms, controlled 500")
    run.stop()
    run.start()
    run.verify_fixture()
