"""真实 HTTP 排队：先固定一个事务阻塞点，再通过 DMV 观察服务进程的两条独立会话。"""
from concurrent.futures import ThreadPoolExecutor

from business_support import CHINESE, require
from loan_fixture import MY, blocked, borrow, close, consistency, control_clock, inventory, stored, wait_for_lock


def reader_lock(reader):
    return f"SELECT ReaderID FROM dbo.Readers WITH (UPDLOCK,HOLDLOCK,INDEX(PK_Readers)) WHERE ReaderID={reader}"


def loan_lock(loan):
    return f"SELECT LoanID FROM dbo.Loans WITH (HOLDLOCK,INDEX(PK_Loans)) WHERE LoanID={loan}"


def compete(run, lock, one, two):
    # 第二条必须在第一条尚未完成时也真正进入 SQL 锁等待，不能只凭线程数量推断并发。
    with ThreadPoolExecutor(2) as pool:
        with blocked(run, lock) as owner:
            left = pool.submit(one)
            first = wait_for_lock(run, owner, left)
            right = pool.submit(two)
            second = wait_for_lock(run, owner, right, first)
            require(len(first) == len(second) == 1 and not left.done() and not right.done(),
                    "two HTTP requests not concurrently blocked")
            run.log(f"Observed SQL LCK waits, gate {owner}, HTTP workers {min(first)} and {min(second)}")
        return left.result(), right.result()


def check_competition(run, first, second, data):
    book, other = data["book"], data["other"]
    # 独立连接独占测试库的副本表，两个读者各自锁定资料、核对资格后均阻塞在分配副本。
    results = compete(run, f"SELECT CopyID FROM dbo.BookCopies WITH (TABLOCKX,HOLDLOCK) WHERE BookID={book}",
                      lambda: borrow(run, first, book, (201, 409)),
                      lambda: borrow(run, second, book, (201, 409)))
    winner, = [result for result in results if "loanId" in result]
    loser, = [result for result in results if "error" in result]
    require(loser["error"]["code"] == "NO_AVAILABLE_COPY" and winner["copyId"] == data["copy"],
            "wrong final copy outcome")
    stored(run, winner)
    require(inventory(run, book) == 0, "final copy still available")
    consistency(run)
    stored(run, close(run, first if winner["readerId"] == 1 else second, winner["loanId"]))
    run.passed("IT-05 two readers contending for one copy, 201 and NO_AVAILABLE_COPY, one release")

    # 读者甲当前在借 5，上限 6。两个不同书目都有库存，仅余唯一名额。
    results = compete(run, reader_lock(1),
                      lambda: borrow(run, first, book, (201, 409)),
                      lambda: borrow(run, first, other, (201, 409)))
    winner, = [result for result in results if "loanId" in result]
    loser, = [result for result in results if "error" in result]
    require(loser["error"]["code"] == "BORROW_LIMIT_REACHED" and winner["readerId"] == 1,
            "wrong quota outcome")
    stored(run, winner)
    require(inventory(run, book) + inventory(run, other) == 1 and
            run.sql("SELECT COUNT(*) FROM dbo.Loans WHERE ReaderID=1 AND LoanStatus='BORROWED'") == "6",
            "reader quota exceeded or incorrect inventory")
    stored(run, close(run, first, winner["loanId"]))
    run.passed("IT-05 same reader, two books, one remaining slot, 201 and BORROW_LIMIT_REACHED")

    for cancel_first in (False, True):
        loan = borrow(run, second, book)
        loan_id = loan["loanId"]
        # 先持有共享借阅锁。第一请求已持读者锁，第二请求阻塞在该读者上，确定终结胜者顺序。
        winner, loser = compete(run, loan_lock(loan_id),
                                lambda: close(run, second, loan_id, cancel_first),
                                lambda: close(run, second, loan_id, not cancel_first, 409, "LOAN_NOT_ACTIVE"))
        expected = "CANCELLED" if cancel_first else "RETURNED"
        require(winner["status"] == expected and loser["error"]["code"] == "LOAN_NOT_ACTIVE" and
                run.call("GET", f"{MY}/{loan_id}", 200, key=second) == winner, "wrong terminal state")
        stored(run, winner)
        require(inventory(run, book) == 1, "wrong number of releases")
        consistency(run)
        run.passed(f"IT-06 {expected} won, competing action got 409, exactly one copy available")


def check_writer_version(run, second, data):
    with ThreadPoolExecutor(1) as pool:
        with blocked(run, reader_lock(2)) as owner:
            pending = pool.submit(borrow, run, second, data["book"], 401, "UNAUTHENTICATED")
            wait_for_lock(run, owner, pending)
            # 保持原值，SQL Server 仍会生成新的 AccountVersion。旧令牌不可在锁等待后继续写。
            require(run.sql("""UPDATE dbo.Accounts SET IsEnabled=IsEnabled
                WHERE ReaderID=2 AND IsEnabled=1; SELECT @@ROWCOUNT;""") == "1", "account version control failed")
        pending.result()
    require(inventory(run, data["book"]) == 1, "stale writer claimed inventory")
    run.call("GET", MY, 401, key=second, code="UNAUTHENTICATED")
    run.call("GET", MY, 200, key=run.login(CHINESE))
    run.passed("BR-001 changed account version while waiting, 401, no inventory write, re-login accepted")


def check_clock_wait(run, key, book, start):
    control_clock(run, start)
    loan = borrow(run, key, book)
    loan_id = loan["loanId"]
    control_clock(run, start + 599999)
    with ThreadPoolExecutor(1) as pool:
        with blocked(run, loan_lock(loan_id)) as owner:
            pending = pool.submit(close, run, key, loan_id, True, 409, "CANCELLATION_WINDOW_EXPIRED")
            wait_for_lock(run, owner, pending)
            control_clock(run, start + 600001)
        pending.result()
    stored(run, loan)
    require(inventory(run, book) == 0, "late cancellation released original copy")
    stored(run, close(run, key, loan_id))
    run.passed("API-15 crossed 599999 to 600001 ms while blocked on loan key, late cancellation refused")
