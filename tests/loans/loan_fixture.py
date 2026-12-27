"""仅用于 Test_Loans。创建独立书目与规则，恢复样例读者资料，保留每条新借阅历史。"""
import contextlib
import datetime as dt
import subprocess
import time
import uuid

from business_support import require

MY = "/api/loans"
ALL = "/api/admin/loans"
EPOCH = dt.datetime(1970, 1, 1, tzinfo=dt.timezone.utc)


def iso(milliseconds):
    return (EPOCH + dt.timedelta(milliseconds=milliseconds)).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def control_clock(run, milliseconds):
    run.server.stdin.write(f"{milliseconds}\n".encode("ascii"))
    run.server.stdin.flush()
    trace = run.folder / f"server_{run.starts}.txt"
    limit = time.monotonic() + 3
    while time.monotonic() < limit:
        if trace.read_text(encoding="utf8").splitlines()[-1:] == [f"Loan UTC ms {milliseconds}"]:
            return
        time.sleep(.01)
    raise AssertionError("loan clock acknowledgement missing")


def consistency(run):
    require(run.sql("""SELECT COUNT(*) FROM dbo.BookCopies c OUTER APPLY (
        SELECT COUNT(*) AS Taken FROM dbo.Loans l WHERE l.CopyID=c.CopyID AND l.LoanStatus='BORROWED'
    ) a WHERE CONVERT(int,c.IsBorrowed)<>a.Taken""") == "0", "loan and copy inventory mismatch")


def inventory(run, book):
    return int(run.sql(f"SELECT AvailableCopies FROM dbo.BookInventory WHERE BookID={book}"))


def stored(run, loan):
    # 独立复核实际外键、状态时间、借期、动态关联、原副本的占用位。
    expected = str(int(loan["status"] == "BORROWED"))
    output = run.sql(f"""SELECT CONCAT(l.ReaderID,':',l.CopyID,':',c.BookID,':',l.LoanStatus COLLATE DATABASE_DEFAULT,':',
                     c.IsBorrowed,':',l.BorrowPeriodDaysSnapshot,':',l.ReaderCategorySnapshot)
        FROM dbo.Loans l JOIN dbo.BookCopies c ON c.CopyID=l.CopyID
        WHERE l.LoanID={int(loan["loanId"])} AND
        l.BorrowedAt=CAST('{loan["borrowedAt"][:-1]}' AS datetime2(3))
        AND l.DueAt=CAST('{loan["dueAt"][:-1]}' AS datetime2(3)) AND
        {time_predicate("ReturnedAt", loan["returnedAt"])}
        AND {time_predicate("CancelledAt", loan["cancelledAt"])}""")
    fields = [loan["readerId"], loan["copyId"], loan["bookId"], loan["status"], expected,
              loan["borrowPeriodDaysSnapshot"], loan["readerCategorySnapshot"]]
    require(output == ":".join(map(str, fields)), "stored loan differs from HTTP response")


def time_predicate(field, value):
    return f"l.{field} IS NULL" if value is None else f"l.{field}=CAST('{value[:-1]}' AS datetime2(3))"


def borrow(run, key, book, expected=201, code=None):
    return run.call("POST", MY, expected, {"bookId": book}, key=key, code=code)


def close(run, key, loan_id, cancel=False, expected=200, code=None):
    path = f"{MY}/{loan_id}" + ("" if cancel else "/return")
    return run.call("DELETE" if cancel else "POST", path, expected, key=key, code=code)


def verify_sample_state(run):
    require(run.db == "LibrarySystem_Test_Loans", "loan fixture isolation")
    check = run.sql("""SELECT CONCAT(r.ReaderID,':',r.ReaderCategoryID,':',r.IsActive,':',
            (SELECT COUNT(*) FROM dbo.Loans l WHERE l.ReaderID=r.ReaderID AND LoanStatus='BORROWED'))
            FROM dbo.Readers r WHERE r.ReaderID IN (1,2) AND
            ((r.ReaderID=1 AND r.DisplayName=N'测试读者甲') OR (r.ReaderID=2 AND r.DisplayName=N'测试读者乙'))
            ORDER BY r.ReaderID;
            SELECT HAS_PERMS_BY_NAME(NULL,NULL,'VIEW SERVER PERFORMANCE STATE')""")
    require(check.splitlines() == ["1:1:1:5", "2:2:1:0", "1"], "unexpected reader state or SQL permissions")
    consistency(run)


@contextlib.contextmanager
def fixture(run):
    verify_sample_state(run)
    prefix = "借阅测试" + uuid.uuid4().hex[:10]
    first = prefix + "甲"
    second = prefix + "乙"
    created = run.sql(f"""BEGIN TRANSACTION;
        INSERT dbo.ReaderCategories(CategoryName, MaxBorrowCount, BorrowPeriodDays) VALUES (N'{first}',6,7);
        DECLARE @a int=SCOPE_IDENTITY();
        INSERT dbo.ReaderCategories(CategoryName, MaxBorrowCount, BorrowPeriodDays) VALUES (N'{second}',2,30);
        DECLARE @b int=SCOPE_IDENTITY();
        INSERT dbo.BookCategories(CategoryName) VALUES (N'{prefix}');
        DECLARE @category int=SCOPE_IDENTITY();
        INSERT dbo.Books(BookCategoryID,Title,Author) VALUES (@category,N'{prefix}一',N'样例作者');
        DECLARE @book int=SCOPE_IDENTITY();
        INSERT dbo.Books(BookCategoryID,Title,Author) VALUES (@category,N'{prefix}二',N'样例作者');
        DECLARE @other int=SCOPE_IDENTITY();
        INSERT dbo.Books(BookCategoryID,Title,Author) VALUES (@category,N'{prefix}空',N'样例作者');
        DECLARE @empty int=SCOPE_IDENTITY();
        INSERT dbo.BookCopies(BookID,ShelfLocation) VALUES (@book,N'测试架一');
        DECLARE @copy int=SCOPE_IDENTITY();
        INSERT dbo.BookCopies(BookID,ShelfLocation) VALUES (@other,N'测试架二');
        UPDATE dbo.Readers SET ReaderCategoryID=CASE ReaderID WHEN 1 THEN @a ELSE @b END WHERE ReaderID IN (1,2);
        COMMIT TRANSACTION;
        SELECT CONCAT(@a,':',@b,':',@book,':',@other,':',@empty,':',@copy,':',@category);""")
    a, b, book, other, empty, copy, category = map(int, created.split(":"))
    run.log(f"Isolated fixtures BookID {book}, {other}, {empty}. ReaderCategoryID {a}, {b}.")
    try:
        yield {"a": a, "b": b, "name": second, "prefix": prefix, "book": book,
               "other": other, "empty": empty, "copy": copy, "category": category}
        consistency(run)
        require(inventory(run, book) == inventory(run, other) == 1, "test copies not released")
        require(run.sql(f"""SELECT COUNT(*) FROM dbo.Loans l JOIN dbo.BookCopies c ON c.CopyID=l.CopyID
            WHERE c.BookID IN ({book},{other}) AND l.LoanStatus='BORROWED'""") == "0", "open loans remained")
    finally:
        restored = run.sql(f"""UPDATE dbo.Readers SET ReaderCategoryID=ReaderID, IsActive=1,
            DisplayName=CASE ReaderID WHEN 1 THEN N'测试读者甲' ELSE N'测试读者乙' END
            WHERE ReaderID IN (1,2) AND ReaderCategoryID IN ({a},{b});
            SELECT @@ROWCOUNT;""")
        # 与前置条件逐项对照，不能仅凭 UPDATE 无异常就认定恢复完成。
        verify_sample_state(run)
        require(restored == "2", "fixture restoration did not update both sample readers")
    run.passed("REV-06 restored two names, categories, eligibility and 5/0 active loans, verified inventory")


@contextlib.contextmanager
def injected_error(run, table, event, condition, number):
    """仅移除本次测试新建的随机触发器。条件要求实际命中正确的事务中间态。"""
    name = "TR_LoanTest_" + uuid.uuid4().hex
    definition = f"""CREATE TRIGGER dbo.{name} ON dbo.{table} AFTER {event} AS
        BEGIN SET NOCOUNT ON;
            IF EXISTS ({condition}) THROW {number},'Injected loan transaction failure',1;
        END"""
    run.sql("EXEC(N'" + definition.replace("'", "''") + "');")
    try:
        yield
        log = (run.folder / f"server_{run.starts}.txt").read_bytes()
        require(f"native={number}".encode() in log, "specific injected error not observed")
    finally:
        run.sql(f"DROP TRIGGER dbo.{name};")


@contextlib.contextmanager
def blocked(run, lock):
    """持有独立 SQL 事务，在调用方观测到真实 HTTP 请求排队后才释放。"""
    require(run.db == "LibrarySystem_Test_Loans", "lock fixture isolation")
    mark = "0x" + uuid.uuid4().hex
    with subprocess.Popen(["sqlcmd", "-S", r".\SQLEXPRESS", "-E", "-C", "-b", "-d", run.db, "-W", "-h", "-1",
                           "-f", "65001"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          creationflags=subprocess.CREATE_NO_WINDOW) as process:
        try:
            process.stdin.write((run.guard + f"\nBEGIN TRANSACTION; {lock}; SET CONTEXT_INFO {mark};\nGO\n").encode())
            process.stdin.flush()
            limit = time.monotonic() + 3
            while time.monotonic() < limit:
                session = run.sql(f"""SELECT session_id FROM sys.dm_exec_sessions
                    WHERE database_id=DB_ID() AND open_transaction_count>0 AND context_info={mark}""")
                if session:
                    yield int(session)
                    break
                require(process.poll() is None, "failed to acquire gate lock")
                time.sleep(.02)
            else:
                raise AssertionError("SQL gate not visible")
        finally:
            if process.poll() is None:
                try:
                    process.communicate(b"ROLLBACK TRANSACTION;\nGO\n", timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=3)
                    raise
                require(process.returncode == 0, "SQL gate rollback failed")


def wait_for_lock(run, owner, pending, seen=None):
    # 只认可本次服务进程、本次数据库、指定阻塞连接造成的真实锁等待。
    seen = seen or set()
    owners = ",".join(map(str, {owner} | seen))
    limit = time.monotonic() + 3
    while time.monotonic() < limit:
        sessions = run.sql(f"""SELECT r.session_id FROM sys.dm_exec_requests r
            JOIN sys.dm_exec_sessions s ON s.session_id=r.session_id
            WHERE r.database_id=DB_ID() AND r.wait_type LIKE 'LCK[_]%'
              AND r.blocking_session_id IN ({owners}) AND s.host_process_id={run.server.pid}
              AND s.program_name='LibrarySystem.Server'""")
        waiting = {int(value) for value in sessions.splitlines()} - seen
        if waiting:
            return waiting
        require(not pending.done(), "request completed before observed SQL lock wait")
        time.sleep(.02)
    raise AssertionError("expected LCK wait was not observed")
