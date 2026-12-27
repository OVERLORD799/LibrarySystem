"""Independent SQL observations. These queries never fetch credential data or simulate API actions."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
import time
import uuid

from business_support import require


def checked_fixture(run):
    require(run.db == "LibrarySystem_Test_BusinessE2E" and run.fixture == "business-businesse2e",
            "expected the dedicated business E2E database")
    require(run.sql("""SELECT COUNT(*) FROM dbo.Accounts a LEFT JOIN dbo.Readers r ON a.ReaderID=r.ReaderID
        WHERE (a.AccountID=1 AND a.ReaderID IS NULL AND a.RoleCode='ADMIN' AND a.IsEnabled=1)
        OR (a.AccountID BETWEEN 2 AND 5 AND a.RoleCode='READER' AND a.ReaderID=a.AccountID-1
        AND a.LoginName=r.ReaderNumber AND a.IsEnabled=IIF(a.AccountID<4,1,0))""") == "5", "fixture accounts")
    require(run.sql("SELECT HAS_PERMS_BY_NAME(NULL,NULL,'VIEW SERVER PERFORMANCE STATE')") == "1", "need DMV")
    return run.sql("""SELECT CONCAT((SELECT COUNT(*) FROM dbo.BookCategories),':',
        (SELECT COUNT(*) FROM dbo.Books),':',(SELECT COUNT(*) FROM dbo.BookCopies),':',
        (SELECT COUNT(*) FROM dbo.ReaderCategories),':',(SELECT COUNT(*) FROM dbo.Readers),':',
        (SELECT COUNT(*) FROM dbo.Accounts),':',(SELECT COUNT(*) FROM dbo.Loans))""")


def net_writes(before, after):
    """One serial E2E suite keeps exactly its independent fixtures and all loan history."""
    left, right = (list(map(int, values.split(":"))) for values in (before, after))
    expected = [1, 3, 1010, 2, 1, 1, 10]
    require(len(left) == len(right) == len(expected) and
            [end - start for start, end in zip(left, right)] == expected, "unexpected writes across seven tables")


def consistency(run):
    require(run.sql("""SELECT COUNT(*) FROM dbo.BookCopies c OUTER APPLY
        (SELECT COUNT(*) n FROM dbo.Loans l WHERE l.CopyID=c.CopyID AND l.LoanStatus='BORROWED') active
        WHERE active.n<>CONVERT(int,c.IsBorrowed)""") == "0", "orphaned stock or duplicate active copy")
    require(run.sql("""SELECT COUNT(*) FROM dbo.Readers r FULL JOIN
        (SELECT LoginName,ReaderID,IsEnabled,PasswordHash FROM dbo.Accounts WHERE RoleCode='READER') a
        ON r.ReaderID=a.ReaderID WHERE r.ReaderID IS NULL OR a.ReaderID IS NULL
        OR a.LoginName<>r.ReaderNumber OR (a.IsEnabled=1 AND a.PasswordHash IS NULL)""") == "0",
        "orphaned reader or account")
    require(run.sql("""SELECT COUNT(*) FROM dbo.Loans l LEFT JOIN dbo.Readers r ON r.ReaderID=l.ReaderID
        LEFT JOIN dbo.BookCopies c ON c.CopyID=l.CopyID LEFT JOIN dbo.Books b ON b.BookID=c.BookID
        WHERE c.CopyID IS NULL OR b.BookID IS NULL OR r.ReaderID IS NULL
        OR l.DueAt<>DATEADD(day,l.BorrowPeriodDaysSnapshot,l.BorrowedAt)
        OR (l.LoanStatus='CANCELLED' AND DATEDIFF_BIG(millisecond,l.BorrowedAt,l.CancelledAt)
            NOT BETWEEN 0 AND 600000)""") == "0", "loan relations, terms or cancellation interval")


def stock(run, book, total, free):
    require(run.sql(f"""SELECT CONCAT(COUNT(*),':',COALESCE(SUM(IIF(IsBorrowed=0,1,0)),0))
        FROM dbo.BookCopies WHERE BookID={book}""") == f"{total}:{free}", "underlying copy count")


def outstanding(run, reader, expected):
    require(int(run.sql(f"""SELECT COUNT(*) FROM dbo.Loans
        WHERE ReaderID={reader} AND LoanStatus='BORROWED'""")) == expected, "SQL outstanding")


def recorded(run, loan, status, reader, book):
    require(loan["status"] == status and loan["readerId"] == reader and loan["bookId"] == book, "loan owner")
    borrowed = datetime.fromisoformat(loan["borrowedAt"])
    require(datetime.fromisoformat(loan["dueAt"]) - borrowed == timedelta(days=loan["borrowPeriodDaysSnapshot"]),
            "UTC due date")
    require(not loan["isOverdue"], "new or closed loan cannot be overdue")
    if status == "CANCELLED":
        require(timedelta(0) <= datetime.fromisoformat(loan["cancelledAt"]) - borrowed <= timedelta(minutes=10),
                "cancel window")
    if status == "RETURNED":
        require(datetime.fromisoformat(loan["returnedAt"]) >= borrowed, "return time")
    # Timestamp strings are parsed and re-serialized before use in SQL, never passed through as raw input.
    filters = []
    for field in ("borrowedAt", "dueAt", "returnedAt", "cancelledAt"):
        if loan[field] is None:
            filters.append("l." + field + " IS NULL")
        else:
            stamp = datetime.fromisoformat(loan[field]).replace(tzinfo=None).isoformat(timespec="milliseconds")
            filters.append(f"l.{field}=CAST('{stamp}' AS datetime2(3))")
    require(run.sql(f"""SELECT COUNT(*) FROM dbo.Loans l JOIN dbo.BookCopies c ON c.CopyID=l.CopyID
        WHERE l.LoanID={loan['loanId']} AND l.ReaderID={reader} AND c.BookID={book}
        AND c.CopyID={loan['copyId']} AND l.LoanStatus='{status}' AND c.IsBorrowed={int(status=='BORROWED')}
        AND l.BorrowPeriodDaysSnapshot={loan['borrowPeriodDaysSnapshot']} AND {' AND '.join(filters)}""") == "1",
        "SQL stored loan timestamps, copy identity and inventory")


def wait_gate(run, owner, future):
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        if future.done():
            future.result()
            raise AssertionError("gate released before competing calls")
        if run.sql(f"SELECT APPLOCK_TEST('public','{owner}','Shared','Session')") == "0":
            return
        time.sleep(.03)
    raise AssertionError("gate not acquired")


def contend(run, reader, first, second):
    """Prove both real server requests wait on our reader key before releasing it."""
    owner = "qa" + uuid.uuid4().hex
    guard = f"""BEGIN TRANSACTION;
        DECLARE @rc int, @id int, @n int=0, @a int, @b int;
        SELECT @id=ReaderID FROM dbo.Readers WITH(UPDLOCK,HOLDLOCK,INDEX(PK_Readers))
            WHERE ReaderID={reader};
        IF @id IS NULL THROW 51901,'Reader missing',1;
        EXEC @rc=sys.sp_getapplock @Resource='{owner}',@LockMode='Exclusive',@LockTimeout=0;
        IF @rc<0 THROW 51902,'Gate unavailable',1;
        DECLARE @end datetime2(3)=DATEADD(second,5,SYSUTCDATETIME());
        WHILE SYSUTCDATETIME()<@end
        BEGIN
            SELECT @n=COUNT(DISTINCT a.session_id), @a=MIN(a.session_id), @b=MAX(a.session_id)
            FROM sys.dm_exec_requests a LEFT JOIN sys.dm_exec_requests b ON a.blocking_session_id=b.session_id
            WHERE a.database_id=DB_ID() AND a.wait_type LIKE 'LCK[_]%'
            AND (a.blocking_session_id=@@SPID OR b.blocking_session_id=@@SPID);
            IF @n=2 BREAK;
            WAITFOR DELAY '00:00:00.020';
        END;
        ROLLBACK;
        SELECT CONCAT(@n,':',@a,':',@b);"""
    with ThreadPoolExecutor(max_workers=3) as pool:
        gate = pool.submit(run.sql, guard)
        wait_gate(run, owner, gate)
        competitors = [pool.submit(fn) for fn in (first, second)]
        evidence = gate.result()
        results = [item.result() for item in competitors]
    n, lo, hi = evidence.split(":")
    require(n == "2" and int(lo) < int(hi), "two distinct SQL lock waiters required")
    run.log("SQL LCK waiters observed on reader key " + str(reader) + " sessions=" + lo + "/" + hi)
    return results


def logout_while_blocked(run, session, observer):
    """Hold Accounts only in this isolated database; observe a waiting read and three logout results."""
    owner = "qa" + uuid.uuid4().hex
    lock = f"""BEGIN TRANSACTION;
        DECLARE @rc int, @id int;
        SELECT @id=AccountID FROM dbo.Accounts WITH(TABLOCKX,HOLDLOCK) WHERE AccountID=1;
        EXEC @rc=sys.sp_getapplock @Resource='{owner}',@LockMode='Exclusive',@LockTimeout=0;
        IF @rc<0 THROW 51903,'Gate unavailable',1;
        WAITFOR DELAY '00:00:07';
        ROLLBACK;
        SELECT 1;"""
    with ThreadPoolExecutor(max_workers=5) as pool:
        gate = pool.submit(run.sql, lock)
        wait_gate(run, owner, gate)
        protected = pool.submit(run.call, "GET", "/api/books", 503, key=observer, code="DB_UNAVAILABLE")
        end = time.monotonic() + 3
        while time.monotonic() < end:
            if run.sql("""SELECT COUNT(*) FROM sys.dm_exec_requests r JOIN sys.dm_exec_requests b
                ON r.blocking_session_id=b.session_id WHERE r.database_id=DB_ID()
                AND r.wait_type LIKE 'LCK[_]%' AND b.wait_type='WAITFOR'""") == "1":
                break
        else:
            raise AssertionError("no blocked account access")
        closes = [pool.submit(run.call, "POST", "/api/auth/logout", (200, 401), key=session) for _ in range(3)]
        replies = [item.result() for item in closes]
        require(not gate.done() and not protected.done(), "logout was not independent of SQL wait")
        require(sum(reply.get("ok") is True for reply in replies) == 1 and
                sum(reply.get("error", {}).get("code") == "UNAUTHENTICATED" for reply in replies) == 2,
                "expected exactly one logout winner")
        protected.result()
        require(gate.result() == "1", "SQL lock not released")
    run.call("GET", "/api/books", 401, key=session, code="UNAUTHENTICATED")
    run.call("GET", "/api/books", 200, key=observer)
    run.log("SQL LCK wait observed, protected GET 503; concurrent logout 200/401/401, recovered GET 401/200")
