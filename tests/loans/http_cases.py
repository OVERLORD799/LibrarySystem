"""FR-006 真实 LibraryServer HTTP、SQL 对账，以及独立借阅时钟的精确边界验证。"""
import datetime as dt
from concurrency import check_clock_wait, check_competition, check_writer_version

from business_support import ADMIN, CHINESE, READER, main, require
from loan_fixture import (ALL, MY, borrow, close, consistency, control_clock, fixture,
                          injected_error, inventory, iso, stored)


def check_input(run, admin, first, second):
    run.call("GET", MY, 401, code="UNAUTHENTICATED")
    for method, path, body in (("GET", MY, None), ("POST", MY, {"bookId": 3}), ("GET", MY+"/4", None),
                               ("POST", MY+"/4/return", None), ("DELETE", MY+"/4", None)):
        run.call(method, path, 403, body, key=admin, code="FORBIDDEN")
    for path in (ALL, ALL+"/4"):
        run.call("GET", path, 403, key=first, code="FORBIDDEN")
    for method, path in (("GET", MY+"/4"), ("POST", MY+"/4/return"), ("DELETE", MY+"/4")):
        run.call(method, path, 404, key=second, code="NOT_FOUND")
    for path in (MY+"/0", MY+"/-1", MY+"/2147483648", MY+"?readerId=2", MY+"?status=borrowed",
                 MY+"?includeCancelled=1", MY+"?bookId=2147483648", MY+"?copyId=1.5", MY+"?page=0",
                 MY+"?pageSize=101", MY+"?status=BORROWED&status=BORROWED"):
        run.call("GET", path, 400, key=first, code="INVALID_ARGUMENT")
    run.call("GET", ALL+"?includeCancelled=true", 400, key=admin, code="INVALID_ARGUMENT")
    run.call("GET", ALL+"?readerId=-1", 400, key=admin, code="INVALID_ARGUMENT")
    for extra in ("readerId", "copyId", "borrowedAt", "dueAt", "returnedAt", "cancelledAt", "status"):
        run.call("POST", MY, 400, {"bookId": 1, extra: 1}, key=second, code="INVALID_ARGUMENT")
    for invalid in (0, -1, 2147483648, 1.0, True, "1", None, []):
        borrow(run, second, invalid, 400, "INVALID_ARGUMENT")
    for method, path in (("POST", MY+"/4/return"), ("DELETE", MY+"/4")):
        run.call(method, path, 400, {"readerId": 1}, key=first, code="INVALID_ARGUMENT")
    run.call("POST", MY, 400, b'{"bookId":1,"bookId":2}', key=second, code="INVALID_ARGUMENT")
    run.call("POST", MY, 415, {"bookId": 3}, key=second, content_type="text/plain", code="UNSUPPORTED_MEDIA_TYPE")
    for chunked in (False, True):
        run.call("POST", MY, 413, b" " * 16385, key=second, chunked=chunked, code="PAYLOAD_TOO_LARGE")
    borrow(run, second, 2147483647, 404, "NOT_FOUND")
    run.call("GET", ALL+"/2147483647", 404, key=admin, code="NOT_FOUND")
    require(run.call("GET", MY+"/4", 200, key=first)["status"] == "BORROWED", "other reader changed record")
    run.passed("API-08/09 owner 404, roles, whitelist, positive IDs, JSON, body and both transport limits")


def check_queries(run, admin, first):
    active = run.call("GET", MY+"?status=BORROWED&pageSize=2", 200, key=first)
    require(active["total"] == 5 and [x["loanId"] for x in active["items"]] == [8, 7], "descending first page")
    for page, expected in ((2, [6, 5]), (3, [4]), (2147483647, [])):
        page_result = run.call("GET", MY+f"?status=BORROWED&pageSize=2&page={page}", 200, key=first)
        require(page_result["total"] == 5 and page_result["page"] == page and
                [x["loanId"] for x in page_result["items"]] == expected, "page offset or total")
    scoped = run.call("GET", ALL+"?readerId=1&copyId=2&bookId=1&status=BORROWED", 200, key=admin)
    require(scoped["total"] == 1 and scoped["items"][0]["loanId"] == 4, "combined admin filters")
    own = run.call("GET", MY+"?bookId=1&copyId=2&status=BORROWED", 200, key=first)
    require(own == scoped, "combined reader filters")
    run.passed("history pagination, maximum page, owner restriction and combined admin filters")


def check_lifecycle(run, admin, first, second, data):
    book, other = data["book"], data["other"]
    borrow(run, second, data["empty"], 409, "NO_AVAILABLE_COPY")
    loan = borrow(run, second, book)
    loan_id = loan["loanId"]
    require(loan["readerId"] == 2 and loan["readerNumber"] == CHINESE and loan["copyId"] == data["copy"] and
            loan["readerCategorySnapshot"] == data["name"] and loan["borrowPeriodDaysSnapshot"] == 30 and
            dt.datetime.fromisoformat(loan["dueAt"]) - dt.datetime.fromisoformat(loan["borrowedAt"]) ==
            dt.timedelta(days=30) and not loan["isOverdue"], "wrong loan assignment or due date")
    stored(run, loan)
    require(inventory(run, book) == 0, "copy not reserved")
    borrow(run, first, book, 409, "NO_AVAILABLE_COPY")
    for method, path in (("GET", f"{MY}/{loan_id}"), ("DELETE", f"{MY}/{loan_id}"),
                         ("POST", f"{MY}/{loan_id}/return")):
        run.call(method, path, 404, key=first, code="NOT_FOUND")
    require(run.call("GET", f"{ALL}/{loan_id}", 200, key=admin) == loan, "admin detail differs")
    require(run.call("GET", MY+f"?bookId={book}&status=BORROWED", 200, key=second)["items"] == [loan],
            "borrow not listed")
    run.passed("FR-006 automatic allocation, no inventory, ownership, real SQL snapshot, active and admin detail")

    # 且仅修改本次新建类别与书目；样例资料在外层 finally 恢复。
    new_name = data["prefix"] + "改"
    run.sql(f"""BEGIN TRANSACTION;
        UPDATE dbo.Readers SET DisplayName=N'读者新姓名', ReaderCategoryID={data["a"]}, IsActive=0 WHERE ReaderID=2;
        UPDATE dbo.ReaderCategories SET CategoryName=N'{new_name}',BorrowPeriodDays=32767
            WHERE ReaderCategoryID={data["b"]};
        UPDATE dbo.Books SET Title=N'修改后的书名',BookCategoryID=1 WHERE BookID={book};
        COMMIT TRANSACTION;""")
    changed = run.call("GET", f"{MY}/{loan_id}", 200, key=second)
    require(changed["displayName"] == "读者新姓名" and changed["title"] == "修改后的书名" and
            changed["bookCategoryName"] == "计算机" and
            changed["currentReaderCategoryName"] == data["prefix"]+"甲", "dynamic join not updated")
    for field in ("readerCategorySnapshot", "borrowPeriodDaysSnapshot", "dueAt", "borrowedAt", "copyId"):
        require(changed[field] == loan[field], "snapshot changed " + field)
    borrow(run, second, other, 409, "READER_INACTIVE")
    returned = close(run, second, loan_id)
    stored(run, returned)
    require(returned["status"] == "RETURNED" and not returned["isOverdue"] and inventory(run, book) == 1,
            "inactive reader could not return")
    for cancel in (False, True):
        close(run, second, loan_id, cancel, 409, "LOAN_NOT_ACTIVE")
    run.sql(f"UPDATE dbo.Readers SET ReaderCategoryID={data['b']},IsActive=1 WHERE ReaderID=2")
    returned = run.call("GET", f"{MY}/{loan_id}", 200, key=second)
    require(returned["currentReaderCategoryName"] == new_name and returned["readerCategorySnapshot"] == data["name"],
            "returned loan failed to preserve original terms after category reassignment")
    current = borrow(run, second, book)
    require(current["readerCategorySnapshot"] == new_name and current["borrowPeriodDaysSnapshot"] == 32767 and
            dt.datetime.fromisoformat(current["dueAt"]) - dt.datetime.fromisoformat(current["borrowedAt"]) ==
            dt.timedelta(days=32767), "updated rule or maximum period overflow")
    # 对同一册的旧借阅再次归还不得释放新持有人的副本。
    close(run, second, loan_id, False, 409, "LOAN_NOT_ACTIVE")
    stored(run, current)
    run.passed("IT-07 current metadata, immutable historical terms, inactive return, 32767-day period, repeated close")

    extra = borrow(run, second, other)
    borrow(run, second, book, 409, "BORROW_LIMIT_REACHED")
    run.sql(f"UPDATE dbo.ReaderCategories SET MaxBorrowCount=1 WHERE ReaderCategoryID={data['b']}")
    borrow(run, second, book, 409, "BORROW_LIMIT_REACHED")
    stored(run, close(run, second, extra["loanId"]))
    borrow(run, second, other, 409, "BORROW_LIMIT_REACHED")
    run.sql("UPDATE dbo.Readers SET IsActive=0 WHERE ReaderID=2")
    cancelled = close(run, second, current["loanId"], True)
    stored(run, cancelled)
    require(cancelled["status"] == "CANCELLED" and inventory(run, book) == 1, "cancel failed")
    for cancel in (True, False):
        close(run, second, current["loanId"], cancel, 409, "LOAN_NOT_ACTIVE")
    for query, expected in (("", [returned]), ("&includeCancelled=true", [cancelled, returned]),
                            ("&status=CANCELLED&includeCancelled=false", [cancelled])):
        require(run.call("GET", f"{MY}?bookId={book}"+query, 200, key=second)["items"] == expected,
                "cancelled visibility contract")
    require(run.call("GET", f"{ALL}?readerId=2&bookId={book}", 200, key=admin)["items"] == [cancelled, returned],
            "admin history omitted cancellation")
    run.sql(f"""UPDATE dbo.Readers SET IsActive=1 WHERE ReaderID=2;
        UPDATE dbo.ReaderCategories SET MaxBorrowCount=2,BorrowPeriodDays=30 WHERE ReaderCategoryID={data["b"]}""")
    run.passed("API-13/14 lowered quota, inactive cancellation, terminal states, cancelled visibility and filters")


def check_rollback(run, second, data):
    book, copy = data["book"], data["copy"]
    count = f"SELECT COUNT(*) FROM dbo.Loans WHERE CopyID={copy}"
    before = run.sql(count)
    # 插入触发器必须能读到已占用的实体，防止故障在占用前触发而冒充回滚。
    on_insert = f"""SELECT 1 FROM inserted AS i JOIN dbo.BookCopies c ON c.CopyID=i.CopyID
        WHERE i.CopyID={copy} AND c.IsBorrowed=1 AND i.ReaderID=2 AND i.LoanStatus='BORROWED'"""
    with injected_error(run, "Loans", "INSERT", on_insert, 51601):
        borrow(run, second, book, 500, "INTERNAL_ERROR")
    require(run.sql(count) == before and inventory(run, book) == 1, "insert failure did not undo claim")
    loan = borrow(run, second, book)
    loan_id = loan["loanId"]
    for cancel, status, native in ((False, "RETURNED", 51602), (True, "CANCELLED", 51603)):
        on_release = f"""SELECT 1 FROM inserted AS i JOIN dbo.Loans l ON l.CopyID=i.CopyID
            WHERE i.CopyID={copy} AND i.IsBorrowed=0 AND l.LoanID={loan_id} AND l.LoanStatus='{status}'"""
        with injected_error(run, "BookCopies", "UPDATE", on_release, native):
            close(run, second, loan_id, cancel, 500, "INTERNAL_ERROR")
        stored(run, loan)
        require(run.call("GET", f"{MY}/{loan_id}", 200, key=second) == loan and inventory(run, book) == 0,
                "release failure left a partial close")
    stored(run, close(run, second, loan_id))
    consistency(run)
    run.passed("IT-06 observed SQL errors 51601/51602/51603, rolled back insert and both release failures")


def check_boundaries(run, data):
    run.stop()
    run.start(run.build / "tests" / "loans" / run.args.configuration / "loan_clock_server.exe")
    key = run.login(CHINESE)
    book = data["book"]
    start = 1700000000123
    for elapsed in (0, 599000, 600000, 600001):
        control_clock(run, start)
        loan = borrow(run, key, book)
        loan_id = loan["loanId"]
        require(loan["borrowedAt"] == iso(start), "UTC millisecond precision lost")
        control_clock(run, start + elapsed)
        if elapsed <= 600000:
            cancelled = close(run, key, loan_id, True)
            require(cancelled["cancelledAt"] == iso(start + elapsed), "cancel millisecond precision lost")
            stored(run, cancelled)
            close(run, key, loan_id, False, 409, "LOAN_NOT_ACTIVE")
        else:
            close(run, key, loan_id, True, 409, "CANCELLATION_WINDOW_EXPIRED")
            stored(run, loan)
            require(inventory(run, book) == 0, "expired cancellation released the copy")
            returned = close(run, key, loan_id)
            require(returned["status"] == "RETURNED" and returned["returnedAt"] == iso(start + elapsed)
                    and inventory(run, book) == 1, "first return after expiry failed to release exactly one copy")
            stored(run, returned)
            for cancel in (False, True):
                close(run, key, loan_id, cancel, 409, "LOAN_NOT_ACTIVE")
                require(inventory(run, book) == 1, "repeated terminal action changed availability")
                stored(run, returned)
            run.passed(f"E2E-02 loan {loan_id} at +600001 ms: return 200, repeat 409, cancel 409, inventory 0 to 1")
        start += 1000000
    run.passed("API-15 controlled HTTP/SQL at 0, 599000, 600000 and 600001 ms")
    check_clock_wait(run, key, book, start)
    start += 1000000
    control_clock(run, start)
    loan = borrow(run, key, book)
    loan_id = loan["loanId"]
    due = start + 30*86400000
    require(loan["dueAt"] == iso(due), "due date is not thirty UTC days")
    for elapsed, expected in ((-1, False), (0, False), (1, True)):
        control_clock(run, due + elapsed)
        require(run.call("GET", f"{MY}/{loan_id}", 200, key=key)["isOverdue"] is expected and
                run.call("GET", f"{MY}?bookId={book}&status=BORROWED", 200, key=key)["items"][0]["isOverdue"]
                is expected, "overdue boundary mismatch")
    # 仅超期不禁止新增借阅。归还后状态即使超过原应还时刻也不再逾期。
    extra = borrow(run, key, data["other"])
    stored(run, close(run, key, extra["loanId"]))
    returned = close(run, key, loan_id)
    require(not returned["isOverdue"] and returned["returnedAt"] == iso(due + 1), "overdue return failed")
    stored(run, returned)
    run.passed("IT-07 due -1/0/+1 ms, overdue remains borrowable, overdue return clears flag")


def exercise(run):
    admin = run.login(ADMIN)
    first = run.login(READER)
    second = run.login(CHINESE)
    check_input(run, admin, first, second)
    check_queries(run, admin, first)
    with fixture(run) as data:
        check_lifecycle(run, admin, first, second, data)
        check_rollback(run, second, data)
        check_competition(run, first, second, data)
        check_writer_version(run, second, data)
        check_boundaries(run, data)


if __name__ == "__main__":
    main("Loans", exercise)
