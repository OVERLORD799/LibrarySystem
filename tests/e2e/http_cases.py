"""Independent E2E-A…H. Inputs and expectations originate in the rubric and contracts."""
import csv
import io
import json
import secrets
import socket
import uuid
from urllib.parse import urlencode

from business_support import ADMIN, HEALTH, LOGIN, LOGOUT, main, require
from observations import (checked_fixture, consistency, contend, logout_while_blocked, net_writes, outstanding,
                          recorded, stock)

BC = "/api/book-categories"
RC = "/api/reader-categories"
BOOKS = "/api/books"
READERS = "/api/readers"
LOANS = "/api/loans"
ALL = "/api/admin/loans"
COPIES = "/api/copies"
BATCH = COPIES + "/batch"


def path(resource, identifier):
    return f"{resource}/{identifier}"


def one(page, expected):
    require(page["total"] == 1 and page["items"] == [expected], "one exact matching row")


def copies(book, n, location, line=1):
    return dict(bookId=book, quantity=n, shelfLocation=location, sourceLine=line)


def fixture_csv(payload):
    """Independent RFC-style CSV input, original physical start lines and UTF-8 BOM."""
    stream = io.StringIO(payload.decode("utf-8-sig"), newline="")
    rows = csv.reader(stream, strict=True)
    require(next(rows) == ["BookID", "Quantity", "ShelfLocation"], "CSV header")
    result = []
    while True:
        start = rows.line_num + 1
        row = next(rows, None)
        if row is None:
            return result
        book, quantity, location = row
        result.append(copies(int(book), int(quantity), location, start))


def credentials(name, value):
    data = {"loginName": name}
    data["password"] = value
    return data


def new_account(profile, value):
    data = dict(profile)
    data["initialPassword"] = value
    return data


class Journey:
    def __init__(self, run):
        self.run = run
        self.tag = uuid.uuid4().hex[:10]
        self.number = "00" + self.tag
        self.value = secrets.token_urlsafe(24)
        self.run.inputs[self.number] = self.value  # include runtime-only test input in leak checks
        self.admin = self.user = None
        self.title = "山海札记+" + self.tag
        self.category = "档案" + self.tag
        self.rule = dict(categoryName="本科生" + self.tag, maxBorrowCount=2, borrowPeriodDays=23)
        self.book_data = dict(title=self.title, author="周知远", publisher="大学出版社", isbn="  ")
        self.profile = dict(readerNumber=self.number, displayName="赵书云", isActive=True)

    def staff(self, method, url, body=None, expected=200, code=None):
        return self.run.call(method, url, expected, body, code=code, key=self.admin)

    def patron(self, method, url, body=None, expected=200, code=None):
        return self.run.call(method, url, expected, body, code=code, key=self.user)

    def add_book(self, title, count=0, **changes):
        body = {**self.book_data, "title": title, **changes}
        if count:
            body["initialCopies"] = dict(quantity=count, shelfLocation="阅览室")
        book = self.staff("POST", BOOKS, body, 201)
        require((book["availableCopies"], book["totalCopies"]) == (count, count), "initial copies")
        return book

    def borrow(self, book=None):
        target = book or self.book
        row = self.patron("POST", LOANS, {"bookId": target}, 201)
        recorded(self.run, row, "BORROWED", self.reader, target)
        return row

    def close(self, loan, cancel=False):
        url = path(LOANS, loan["loanId"])
        result = self.patron("DELETE", url) if cancel else self.patron("POST", url + "/return")
        require(result["copyId"] == loan["copyId"] and result["loanId"] == loan["loanId"], "wrong closure")
        recorded(self.run, result, "CANCELLED" if cancel else "RETURNED", self.reader, loan["bookId"])
        return result

    def a(self):
        run = self.run
        session = run.call("POST", LOGIN, 200, credentials(ADMIN, run.inputs[ADMIN]))
        require(session["role"] == "ADMIN" and session["readerId"] is None, "admin login")
        self.admin = session["accessToken"]
        bc = self.staff("POST", BC, {"categoryName": self.category}, 201)
        rc = self.staff("POST", RC, self.rule, 201)
        self.bc, self.rc = bc["bookCategoryId"], rc["readerCategoryId"]
        require(self.staff("GET", path(BC, self.bc)) == bc and self.staff("GET", path(RC, self.rc)) == rc,
                "category details")
        one(self.staff("GET", BC + "?keyword=" + self.tag), bc)
        one(self.staff("GET", RC + "?keyword=" + self.tag), rc)
        self.profile.update(readerCategoryId=self.rc)
        self.book_data.update(bookCategoryId=self.bc)
        book = self.add_book(self.title)
        self.book = book["bookId"]
        require(book["isbn"] is None and book["categoryName"] == self.category, "empty ISBN and category")
        existing = self.staff("POST", BATCH, {"previewOnly": False, "items": [copies(self.book, 3, "东馆二楼")]}, 201)
        self.ids = {item["copyId"] for item in existing["copies"]}
        require(len(self.ids) == 3, "three distinct copies")
        stock(run, self.book, 3, 3)
        person = self.staff("POST", READERS, new_account(self.profile, self.value), 201)
        self.reader = person["readerId"]
        require(person["readerNumber"] == person["loginName"] == self.number and
                person["currentReaderCategoryName"] == self.rule["categoryName"], "leading zeros and category")
        require(self.staff("GET", path(READERS, self.reader)) == person, "reader detail")
        one(self.staff("GET", READERS + "?" + urlencode(dict(keyword=self.number, readerCategoryId=self.rc,
                                                               isActive="true"))), person)
        require(run.sql(f"""SELECT COUNT(*) FROM dbo.Readers r JOIN dbo.Accounts a ON r.ReaderID=a.ReaderID
            WHERE r.ReaderID={self.reader} AND r.ReaderNumber=N'{self.number}' AND a.LoginName=r.ReaderNumber
            AND a.IsEnabled=1 AND a.RoleCode='READER' AND a.PasswordHash IS NOT NULL""") == "1", "linked account")
        self.staff("POST", LOGOUT)
        self.staff("GET", READERS, expected=401, code="UNAUTHENTICATED")
        session = run.call("POST", LOGIN, 200, credentials(self.number, self.value))
        require(session["role"] == "READER" and session["readerId"] == self.reader, "new reader login")
        self.user = session["accessToken"]
        catalog = self.patron("GET", BOOKS + "?" + urlencode(dict(keyword=self.title, bookCategoryId=self.bc,
                                                                  availableOnly="true")))
        one(catalog, {**book, "totalCopies": 3, "availableCopies": 3})
        loan = self.borrow()
        require(loan["copyId"] in self.ids and loan["borrowPeriodDaysSnapshot"] == 23 and
                loan["readerCategorySnapshot"] == self.rule["categoryName"], "terms and allocation")
        require(self.patron("GET", path(BOOKS, self.book))["availableCopies"] == 2, "free count while borrowed")
        one(self.patron("GET", LOANS + "?status=BORROWED"), loan)
        outstanding(run, self.reader, 1)
        stock(run, self.book, 3, 2)
        self.first = self.close(loan)
        stock(run, self.book, 3, 3)
        outstanding(run, self.reader, 0)
        self.admin = run.login()
        one(self.staff("GET", ALL + f"?readerId={self.reader}&status=RETURNED"), self.first)
        require(self.staff("GET", path(ALL, loan["loanId"])) == self.first, "admin detail")
        return f"book={self.book} reader={self.reader} loan={loan['loanId']} stock 3-2-3, SQL +23d"

    def b(self):
        cancelled = self.close(self.borrow(), cancel=True)
        stock(self.run, self.book, 3, 3)
        one(self.patron("GET", LOANS), self.first)
        require(self.patron("GET", LOANS + "?includeCancelled=true")["items"] == [cancelled, self.first],
                "default filter and descending history")
        one(self.patron("GET", LOANS + "?includeCancelled=false&status=CANCELLED"), cancelled)
        url = path(LOANS, cancelled["loanId"])
        self.patron("POST", url + "/return", expected=409, code="LOAN_NOT_ACTIVE")
        self.patron("DELETE", url, expected=409, code="LOAN_NOT_ACTIVE")
        require(self.patron("GET", url) == cancelled, "logical delete retained")
        recorded(self.run, cancelled, "CANCELLED", self.reader, self.book)
        stock(self.run, self.book, 3, 3)
        return f"loan={cancelled['loanId']} default=1 full=2 repeat=409/409, stock 3"

    def c(self):
        first, second = self.borrow(), self.borrow()
        self.patron("POST", LOANS, {"bookId": self.book}, 409, "BORROW_LIMIT_REACHED")
        outstanding(self.run, self.reader, 2)
        stock(self.run, self.book, 3, 1)
        self.close(first)
        third = self.borrow()
        self.close(second)
        other = self.add_book("海图" + self.tag, 1)["bookId"]
        results = contend(self.run, self.reader, *[
            lambda b=b: self.patron("POST", LOANS, {"bookId": b}, (201, 409)) for b in (self.book, other)])
        winners = [row for row in results if row.get("status") == "BORROWED"]
        require(len(winners) == 1 and sum(row.get("error", {}).get("code") == "BORROW_LIMIT_REACHED"
                                         for row in results) == 1, "quota contention")
        win = winners[0]
        recorded(self.run, win, "BORROWED", self.reader, win["bookId"])
        outstanding(self.run, self.reader, 2)
        stock(self.run, self.book, 3, 2 - int(win["bookId"] == self.book))
        stock(self.run, other, 1, int(win["bookId"] == self.book))
        self.close(third)
        self.close(win)
        outstanding(self.run, self.reader, 0)
        stock(self.run, self.book, 3, 3)
        stock(self.run, other, 1, 1)
        self.other = other
        return f"limit 2, third blocked, post-return accepted, contention 201/409, winner={win['loanId']}"

    def d(self):
        loan = self.borrow()
        moved = dict(categoryName="研究生" + self.tag, maxBorrowCount=1, borrowPeriodDays=31)
        group = self.staff("POST", RC, moved, 201)["readerCategoryId"]
        self.profile.update(displayName="赵澄", readerCategoryId=group)
        self.staff("PUT", path(READERS, self.reader), self.profile)
        self.staff("PUT", path(RC, self.rc), {**self.rule, "borrowPeriodDays": 1, "categoryName": "校友" + self.tag})
        self.staff("PUT", path(RC, group), {**moved, "borrowPeriodDays": 32})
        self.category = "方志" + self.tag
        self.staff("PUT", path(BC, self.bc), {"categoryName": self.category})
        self.title = "重修方志" + self.tag
        self.book_data.update(title=self.title)
        self.staff("PUT", path(BOOKS, self.book), self.book_data)
        updated = self.patron("GET", path(LOANS, loan["loanId"]))
        require(updated == {**loan, "title": self.title, "bookCategoryName": self.category,
                            "currentReaderCategoryName": moved["categoryName"], "displayName": "赵澄"},
                "only joined fields may change")
        require(self.run.sql(f"""SELECT COUNT(*) FROM dbo.Loans WHERE LoanID={loan['loanId']}
            AND ReaderCategorySnapshot=N'{self.rule['categoryName']}' AND BorrowPeriodDaysSnapshot=23""") == "1",
                "original stored terms")
        self.close(updated)
        fresh = self.borrow()
        require(fresh["borrowPeriodDaysSnapshot"] == 32 and fresh["readerCategorySnapshot"] == moved["categoryName"],
                "new rule for future loans")
        self.close(fresh)
        self.moved = group
        return f"old loan={loan['loanId']} SQL +23d, new loan={fresh['loanId']} SQL +32d, four live fields"

    def e(self):
        run = self.run
        old = self.number
        second = run.login(old, self.value)
        pre = self.patron("GET", LOANS + "?includeCancelled=true")
        self.staff("PUT", path(READERS, self.reader), {**self.profile, "readerNumber": ADMIN}, 409,
                   "DUPLICATE_LOGIN_NAME")
        require(self.patron("GET", LOANS + "?includeCancelled=true") == pre, "rollback preserved session")
        self.number += "9"
        self.profile.update(readerNumber=self.number)
        changed = self.staff("PUT", path(READERS, self.reader), self.profile)
        require(changed["readerNumber"] == changed["loginName"] == self.number and
                changed["readerId"] == self.reader, "permanent reader ID")
        for key in (self.user, second):
            run.call("GET", LOANS, 401, key=key, code="UNAUTHENTICATED")
        run.login(old, self.value, 401)
        self.user = run.login(self.number, self.value)
        after = self.patron("GET", LOANS + "?includeCancelled=true")
        require(after["items"] == [{**row, "readerNumber": self.number} for row in pre["items"]],
                "all loan identities retained")
        require(run.sql(f"""SELECT COUNT(*) FROM dbo.Accounts a JOIN dbo.Readers r ON r.ReaderID=a.ReaderID
            JOIN dbo.Loans l ON r.ReaderID=l.ReaderID WHERE r.ReaderID={self.reader}
            AND a.LoginName=N'{self.number}' AND r.ReaderNumber=a.LoginName""") == str(pre["total"]),
                "database account and history")
        return f"two old sessions and old name rejected, retained reader={self.reader} history={pre['total']}"

    def f(self):
        # A distinct terminal-only copy and an unrelated record for each successful physical delete.
        run = self.run
        for url in (path(BC, self.bc), path(RC, self.moved), path(BOOKS, self.book),
                    path(COPIES, self.first["copyId"]), path(READERS, self.reader)):
            self.staff("DELETE", url, expected=409, code="IN_USE")
        only = self.add_book("仅撤销" + self.tag, 1)
        undone = self.close(self.borrow(only["bookId"]), cancel=True)
        self.staff("DELETE", path(COPIES, undone["copyId"]), expected=409, code="IN_USE")
        recorded(run, undone, "CANCELLED", self.reader, only["bookId"])
        bc = self.staff("POST", BC, {"categoryName": "可移除" + self.tag}, 201)["bookCategoryId"]
        isbn = "978" + str(secrets.randbelow(10**10)).zfill(10)
        book = self.add_book("工具书" + self.tag, bookCategoryId=bc, isbn=isbn)
        self.staff("POST", BOOKS, {**self.book_data, "isbn": isbn}, 409, "DUPLICATE")
        copy_url = path(BOOKS, book["bookId"]) + "/copies"
        initial = self.staff("POST", copy_url, {"quantity": 1, "shelfLocation": "西一"}, 201)["copies"]
        require(len(initial) == 1, "single addition")
        copy = initial[0]
        url = path(COPIES, copy["copyId"])
        require(self.staff("GET", url) == copy, "single copy detail")
        self.staff("PUT", url, {"shelfLocation": "西二", "isBorrowed": True}, 400, "INVALID_ARGUMENT")
        changed = self.staff("PUT", url, {"shelfLocation": "西二"})
        require(changed == {**copy, "shelfLocation": "西二"}, "only location changed")
        one(self.staff("GET", copy_url + "?isBorrowed=false"), changed)
        self.staff("DELETE", url)
        self.staff("DELETE", path(BOOKS, book["bookId"]))
        self.staff("DELETE", path(BC, bc))
        rc = self.staff("POST", RC, {**self.rule, "categoryName": "临时" + self.tag}, 201)["readerCategoryId"]
        number = "临时" + self.tag
        profile = new_account({**self.profile, "readerCategoryId": rc, "readerNumber": number}, self.value)
        item = self.staff("POST", READERS, profile, 201)
        key = run.login(number, self.value)
        self.staff("DELETE", path(READERS, item["readerId"]))
        self.staff("DELETE", path(RC, rc))
        run.call("GET", LOANS, 401, key=key, code="UNAUTHENTICATED")
        run.login(number, self.value, 401)
        for target in (url, path(BOOKS, book["bookId"]), path(BC, bc),
                       path(READERS, item["readerId"]), path(RC, rc)):
            self.staff("GET", target, expected=404, code="NOT_FOUND")
        require(run.sql(f"""SELECT (SELECT COUNT(*) FROM dbo.Readers WHERE ReaderID={item['readerId']})+
            (SELECT COUNT(*) FROM dbo.Accounts WHERE ReaderID={item['readerId']})+
            (SELECT COUNT(*) FROM dbo.ReaderCategories WHERE ReaderCategoryID={rc})+
            (SELECT COUNT(*) FROM dbo.BookCategories WHERE BookCategoryID={bc})+
            (SELECT COUNT(*) FROM dbo.Books WHERE BookID={book['bookId']})+
            (SELECT COUNT(*) FROM dbo.BookCopies WHERE CopyID={copy['copyId']})""") == "0",
            "removed unrelated entries still persisted")
        return "six linked deletions blocked, six unlinked SQL rows absent, deleted session/login 401"

    def g(self):
        run = self.run
        before = (3, 1)
        def check(sizes):
            for book, count in zip((self.book, self.other), sizes):
                stock(run, book, count, count)

        text = ("BookID,Quantity,ShelfLocation\r\n"
                f'{self.book},1,"一楼, ""史料""\r\n甲架"\r\n'
                f"{self.other},2,二楼\r\n{self.book},2,三楼\r\n")
        items = fixture_csv(text.encode("utf-8-sig"))
        require(items == fixture_csv(text.encode()) and [i["sourceLine"] for i in items] == [2, 4, 5],
                "multiline CSV row starts")
        check(before)
        require(self.staff("POST", BATCH, {"items": items, "previewOnly": True}) ==
                {"recordCount": 3, "totalCopies": 5}, "CSV preview")
        check(before)
        result = self.staff("POST", BATCH, {"items": items, "previewOnly": False}, 201)["copies"]
        require([(v["bookId"], v["shelfLocation"]) for v in result] ==
                [(i["bookId"], i["shelfLocation"]) for i in items for _ in range(i["quantity"])],
                "expanded copy order and location")
        require(len(set(v["copyId"] for v in result)) == 5 and not any(v["isBorrowed"] for v in result),
                "distinct new free copies")
        after = (6, 3)
        check(after)
        require(run.sql(f"""SELECT COUNT(*) FROM dbo.BookCopies WHERE CopyID={result[0]['copyId']}
            AND ShelfLocation=N'一楼, "史料"'+NCHAR(13)+NCHAR(10)+N'甲架'""") == "1", "physical newlines in SQL")

        # A valid second record goes stale between preview and commit.
        removed = self.add_book("预览后删除" + self.tag)["bookId"]
        pending = [items[0], {**items[1], "bookId": removed}]
        require(self.staff("POST", BATCH, {"items": pending, "previewOnly": True})["totalCopies"] == 3,
                "pre-deletion preview")
        self.staff("DELETE", path(BOOKS, removed))
        error = self.staff("POST", BATCH, {"items": pending, "previewOnly": False}, 400, "INVALID_BATCH")
        issues = error["error"]["issues"]
        require(len(issues) == 1 and issues[0]["recordNumber"] == 2 and issues[0]["sourceLine"] == 4
                and issues[0]["field"] == "bookId" and issues[0]["reason"].strip(), "revalidation failure position")
        check(after)
        large = [copies(self.book, 500, "北区"), copies(self.other, 500, "南区", 2)]
        self.staff("POST", BATCH, {"items": large + [items[0]], "previewOnly": False}, 400, "BATCH_SIZE_EXCEEDED")
        check(after)
        batch = self.staff("POST", BATCH, {"items": large, "previewOnly": False}, 201)["copies"]
        require(len(batch) == len({x["copyId"] for x in batch}) == 1000, "1000 unique generated keys")
        check((506, 503))
        return "preview=3/5 commit=5, revalidation record 2 physical line 4, 1001 denied, 1000 stored"

    def h(self):
        run = self.run
        run.call("GET", BOOKS, 401, code="UNAUTHENTICATED")
        self.patron("GET", READERS, expected=403, code="FORBIDDEN")
        self.patron("GET", ALL, expected=403, code="FORBIDDEN")
        self.patron("GET", LOANS + "?readerId=1", expected=400, code="INVALID_ARGUMENT")
        self.patron("POST", LOANS, {"bookId": self.book, "copyId": self.first["copyId"]}, 400, "INVALID_ARGUMENT")
        self.staff("POST", LOANS, {"bookId": self.book}, 403, "FORBIDDEN")
        row = self.borrow()
        url = path(LOANS, row["loanId"])
        other = run.login("0001")
        for verb, endpoint in [("GET", url), ("POST", url + "/return"), ("DELETE", url)]:
            run.call(verb, endpoint, 404, key=other, code="NOT_FOUND")
            self.staff(verb, endpoint, expected=403, code="FORBIDDEN")
        recorded(run, row, "BORROWED", self.reader, self.book)
        self.staff("PUT", path(READERS, self.reader), {**self.profile, "isActive": False})
        self.patron("POST", LOANS, {"bookId": self.other}, 409, "READER_INACTIVE")
        self.close(row)
        self.staff("PUT", path(READERS, self.reader), self.profile)
        try:
            require(run.sql(f"""UPDATE dbo.Accounts SET IsEnabled=0
                WHERE ReaderID={self.reader} AND LoginName=N'{self.number}' AND IsEnabled=1;
                SELECT @@ROWCOUNT""") == "1", "disabled new QA account")
            self.patron("GET", LOANS, expected=401, code="UNAUTHENTICATED")
            run.login(self.number, self.value, 401)
        finally:
            require(run.sql(f"""UPDATE dbo.Accounts SET IsEnabled=1
                WHERE ReaderID={self.reader} AND LoginName=N'{self.number}' AND IsEnabled=0;
                SELECT @@ROWCOUNT""") == "1", "restored new QA account")
        self.patron("GET", LOANS, expected=401, code="UNAUTHENTICATED")
        self.user = run.login(self.number, self.value)
        logout_while_blocked(run, self.user, self.admin)
        run.stop()
        try:
            with socket.create_connection(("127.0.0.1", run.port), timeout=3):
                raise AssertionError("unexpected service after stop")
        except ConnectionRefusedError:
            pass
        run.start(bad=True)
        require(run.call("GET", HEALTH, 503, code="DB_UNAVAILABLE")["database"] == "down", "database unavailable")
        run.login(ADMIN, expected=503)
        run.stop()
        # The clock binary enforces the Integration database. The companion test
        # in session_clock.py runs inside that dedicated process, never on this fixture.
        run.start()
        self.staff("GET", READERS, expected=401, code="UNAUTHENTICATED")
        self.admin = run.login()
        self.user = run.login(self.number, self.value)
        require(self.patron("GET", url)["status"] == "RETURNED", "persistent closure after restart")
        self.staff("GET", path(READERS, self.reader))
        self.patron("POST", LOGOUT)
        self.staff("POST", LOGOUT)
        return "401/403/404, inactive return, account disable, locked SQL logout, offline/restart"


def exercise(run):
    before = checked_fixture(run)
    consistency(run)
    run.log("Initial BC/B/Copy/RC/R/A/L " + before)
    journey = Journey(run)
    results = {}
    for letter in "abcdefgh":
        case = "E2E-" + letter.upper()
        run.log("START " + case)
        start = len(run.events)
        try:
            actual = getattr(journey, letter)()
            consistency(run)
        except Exception:
            run.log("FAIL " + case + " inspect runner frame and preceding checks")
            raise
        results[case] = {"status": "PASS", "actual": actual, "requests": len(run.events) - start}
        run.passed(case + " " + actual + " requests=" + str(results[case]["requests"]))
    expected = {route["operationId"] for methods in run.spec["paths"].values() for route in methods.values()}
    successful = {name for name, status in run.events if status in (200, 201)}
    require(len(expected) == 36 and successful == expected, "36 successful documented operations required")
    after = checked_fixture(run)
    run.log("Final BC/B/Copy/RC/R/A/L " + after)
    net_writes(before, after)
    (run.folder / "cases.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf8")


if __name__ == "__main__":
    main("BusinessE2E", exercise)
