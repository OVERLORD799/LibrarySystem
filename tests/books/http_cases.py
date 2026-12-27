"""FR-002/003. Exercise the real handler, store and SQL Server using isolated marked rows only."""
import json
import uuid
from urllib.parse import quote

from business_support import LOGOUT, READER, main, require

CATEGORIES = "/api/book-categories"
BOOKS = "/api/books"
COPIES = "/api/copies"
BATCH = "/api/copies/batch"
MISSING = 2147483647


def exercise(run):
    require(run.db == "LibrarySystem_Test_Books" and run.fixture == "business-books", "books only")
    admin, reader = run.login(), run.login(READER)
    tag = uuid.uuid4().hex[:12]
    unique = "书库" + tag
    isbn = "978" + str(int(tag, 16) % 10 ** 10).zfill(10)

    def call(method, path, expected=200, body=None, **options):
        options.setdefault("key", admin)
        return run.call(method, path, expected, body, **options)

    def check_missing(method, path, body=None):
        call(method, path, 404, body, code="NOT_FOUND")

    def invalid(method, path, body=None):
        call(method, path, 400, body, code="INVALID_ARGUMENT")

    def blocked(path):
        call("DELETE", path, 409, code="IN_USE")

    def inventory(book):
        return run.sql(f"SELECT CONCAT(TotalCopies,':',AvailableCopies) FROM dbo.BookInventory WHERE BookID={book}")

    def preview(rows, expected=200, **options):
        return call("POST", BATCH, expected, {"previewOnly": True, "items": rows}, **options)

    def commit(rows, expected=201, **options):
        return call("POST", BATCH, expected, {"previewOnly": False, "items": rows}, **options)

    def row(book, count, location, line):
        return {"bookId": book, "quantity": count, "shelfLocation": location, "sourceLine": line}

    def ensure_issue(result, field, line, number=2):
        issues = result["error"]["issues"]
        require(len(issues) == 1 and issues[0]["field"] == field and issues[0]["recordNumber"] == number
                and issues[0]["sourceLine"] == line and issues[0]["reason"].strip(), "wrong issue location")

    # Anonymous, reader and administrator identities must not be interchangeable.
    catalog = (CATEGORIES, CATEGORIES + "/1", BOOKS, BOOKS + "/1")
    protected = [("POST", CATEGORIES, {}), ("PUT", CATEGORIES + "/1", {}), ("DELETE", CATEGORIES + "/1", None),
                 ("POST", BOOKS, {}), ("PUT", BOOKS + "/1", {}), ("DELETE", BOOKS + "/1", None),
                 ("POST", BATCH, {}), ("GET", BOOKS + "/1/copies", None), ("POST", BOOKS + "/1/copies", {}),
                 ("GET", COPIES + "/1", None), ("PUT", COPIES + "/1", {}), ("DELETE", COPIES + "/1", None)]
    for path in catalog:
        call("GET", path, 401, key=None, code="UNAUTHENTICATED")
        call("GET", path, key=reader)
    for method, path, body in protected:
        call(method, path, 401, body, key=None, code="UNAUTHENTICATED")
        call(method, path, 403, body, key=reader, code="FORBIDDEN")
    run.passed("API-09 anonymous 16 denied, reader 4 catalog reads and 12 administrative denials")

    for bad in ["", " \t　", "A" * 59 + "📚", "x\0y", 10, None]:
        invalid("POST", CATEGORIES, {"categoryName": bad})
    invalid("POST", CATEGORIES, b'{"categoryName":"x","categoryName":"x"}')
    invalid("POST", CATEGORIES, {"categoryName": unique, "bookCategoryId": 1})
    for query in ("?page=0", "?page=2147483648", "?pageSize=101", "?unknown=1", "?page=1&page=1",
                  "?keyword=%20", "?keyword=%ff", "?keyword=%00", "?keyword=" + "x" * 201):
        invalid("GET", CATEGORIES + query)
    for path in ("/0", "/a", "/2147483648"):
        invalid("GET", CATEGORIES + path)
    category_input = {"categoryName": unique}
    category = call("POST", CATEGORIES, 201, category_input)
    cid = category["bookCategoryId"]
    category_path = f"{CATEGORIES}/{cid}"
    require(category == call("GET", category_path, key=reader), "category readback")
    call("POST", CATEGORIES, 409, category_input, code="DUPLICATE")
    call("PUT", category_path, 409, {"categoryName": "计算机"}, code="DUPLICATE")
    new_name = unique + " 增订"
    renamed = call("PUT", category_path, 200, {"categoryName": new_name})
    require(renamed == {"bookCategoryId": cid, "categoryName": new_name}, "category changed")
    matches = call("GET", CATEGORIES + "?keyword=" + quote(new_name) + "&pageSize=1")
    require(matches["total"] == 1 and matches["items"] == [renamed], "category keyword")
    for method in ("GET", "PUT", "DELETE"):
        check_missing(method, f"{CATEGORIES}/{MISSING}", category_input if method == "PUT" else None)
    run.passed("FR-002 category CRUD except final deletion, UTF-16, duplicates, invalid queries, missing records")

    def book_input(title, number=None):
        return {"bookCategoryId": cid, "title": title, "author": "文澜 " + unique,
                "publisher": None, "isbn": number}

    first = book_input("索引、事务与恢复 " + unique, isbn)
    for field, bad in [("isbn", "a" * 10), ("isbn", "123456789x"), ("title", "  "),
                       ("title", "📕" * 101), ("author", "\t"), ("publisher", ""),
                       ("bookCategoryId", 1.0), ("bookCategoryId", True), ("bookCategoryId", 2 ** 40)]:
        invalid("POST", BOOKS, {**first, field: bad})
    for extra in ({"totalCopies": 5}, {"initialCopies": {"quantity": 1, "shelfLocation": "　"}},
                  {"initialCopies": {"quantity": 2, "shelfLocation": "X", "isBorrowed": True}}):
        invalid("POST", BOOKS, {**first, **extra})
    check_missing("POST", BOOKS, {**first, "bookCategoryId": MISSING})
    call("POST", BOOKS, 400, {**first, "initialCopies": {"quantity": 1001, "shelfLocation": "架"}},
         code="BATCH_SIZE_EXCEEDED")
    a = call("POST", BOOKS, 201, {**first, "initialCopies": {"quantity": 2, "shelfLocation": "A-01"}})
    aid = a["bookId"]
    apath = f"{BOOKS}/{aid}"
    require(a == {**first, "bookId": aid, "categoryName": new_name, "totalCopies": 2, "availableCopies": 2}
            and inventory(aid) == "2:2", "book initial inventory")
    call("POST", BOOKS, 409, first, code="DUPLICATE")
    blocked(category_path)
    blocked(apath)
    second = book_input(unique + " B %_[]", "")
    b = call("POST", BOOKS, 201, second)
    bid = b["bookId"]
    bpath = f"{BOOKS}/{bid}"
    third = call("POST", BOOKS, 201, book_input(unique + " C", "\t　 "))
    tid = third["bookId"]
    tpath = f"{BOOKS}/{tid}"
    require(b["isbn"] is None and third["isbn"] is None and inventory(bid) == "0:0" and
            run.sql(f"SELECT COUNT(*) FROM dbo.Books WHERE BookID IN ({bid},{tid}) AND ISBN IS NULL") == "2",
            "blank ISBN stored as multiple NULLs")
    call("PUT", bpath, 409, {**second, "isbn": isbn}, code="DUPLICATE")
    require(call("GET", bpath) == b, "duplicate update unchanged")
    invalid("PUT", apath, {**first, "initialCopies": {"quantity": 1, "shelfLocation": "A"}})
    changed = call("PUT", apath, 200, {**first, "publisher": "教学出版社", "bookCategoryId": 1})
    require(changed["categoryName"] == "计算机" and changed["publisher"] == "教学出版社"
            and changed["totalCopies"] == 2 and changed["bookId"] == aid, "book recategorized")
    require(call("PUT", apath, 200, first) == a and call("GET", apath, key=reader) == a,
            "book update and catalog read")
    for method in ("GET", "PUT", "DELETE"):
        check_missing(method, f"{BOOKS}/{MISSING}", first if method == "PUT" else None)
    run.passed("FR-003, BR-008/009, API-11/12 Chinese book, null/unique ISBN, initial copies, category references")

    for keyword, expected in ((first["title"], [a]), (first["author"], [a, b, third]),
                              (isbn, [a]), (unique + " B %_[]", [b]), (unique + "%", []),
                              (unique + "' AND 1=1", [])):
        found = call("GET", BOOKS + "?keyword=" + quote(keyword), key=reader)
        require(found["items"] == expected and found["total"] == len(expected), "literal book search")
    query = BOOKS + f"?bookCategoryId={cid}"
    require(call("GET", query + "&availableOnly=true")["items"] == [a], "only available")
    require(call("GET", query + "&page=2&pageSize=1")["items"] == [b], "second page order")
    require(call("GET", query + "&page=2147483647&pageSize=100") ==
            {"page": 2147483647, "pageSize": 100, "items": [], "total": 3}, "64-bit empty page")
    require(call("GET", BOOKS + "?bookCategoryId=2147483647")["total"] == 0, "empty filter")
    invalid("GET", BOOKS + "?availableOnly=1")
    require(call("GET", BOOKS + "/1")["availableCopies"] == 2 and
            call("GET", BOOKS + "/1/copies?isBorrowed=true")["items"][0]["copyId"] == 2,
            "borrowed seed filtered")
    run.passed("API-18 typed filters, title/author/ISBN literal search, paged empty data and dynamic inventory")

    for copy_id in (1, 4, 2):  # RETURNED only, CANCELLED only and currently BORROWED.
        blocked(f"{COPIES}/{copy_id}")
    copy_body = {"quantity": 1, "shelfLocation": "南区-2架"}
    check_missing("GET", f"{BOOKS}/{MISSING}/copies")
    check_missing("POST", f"{BOOKS}/{MISSING}/copies", copy_body)
    added = call("POST", apath + "/copies", 201, copy_body)["copies"]
    require(len(added) == 1 and inventory(aid) == "3:3", "single copy")
    copy = added[0]
    copy_path = f"{COPIES}/{copy['copyId']}"
    require(call("GET", copy_path) == copy and copy["bookId"] == aid and not copy["isBorrowed"], "copy read")
    invalid("PUT", copy_path, {"shelfLocation": "新架", "isBorrowed": True})
    invalid("PUT", copy_path, {"shelfLocation": "新架", "bookId": bid})
    invalid("PUT", copy_path, {"shelfLocation": "　"})
    moved = call("PUT", copy_path, 200, {"shelfLocation": "东区 C-3"})
    require(moved == {**copy, "shelfLocation": "东区 C-3"} and call("GET", copy_path) == moved, "move only")
    require(call("DELETE", copy_path) == {"ok": True} and inventory(aid) == "2:2", "unused copy removed")
    for method in ("GET", "PUT", "DELETE"):
        check_missing(method, copy_path, {"shelfLocation": "南"} if method == "PUT" else None)
    run.passed("BR-008 copy CRUD, borrowed/returned/cancelled protected, no move to another book or manual claim")

    head = row(aid, 1, "前排", 2)
    tail = row(bid, 1, '架,"东"\r\n区', 5)
    for field, value in (("bookId", 0), ("bookId", MISSING), ("bookId", "5"),
                         ("quantity", -1), ("quantity", 0), ("quantity", 2.5), ("quantity", True),
                         ("shelfLocation", " 　"), ("shelfLocation", None), ("shelfLocation", "📕" * 41),
                         ("sourceLine", 0), ("sourceLine", 2 ** 31), ("isBorrowed", False)):
        for operation in (preview, commit):
            rejected = operation([head, {**tail, field: value}], 400, code="INVALID_BATCH")
            ensure_issue(rejected, "items" if field == "isBorrowed" else field, None if field == "sourceLine" else 5)
    invalid("POST", BATCH, {"items": [head]})
    invalid("POST", BATCH, {"previewOnly": True, "items": [], "role": "ADMIN"})
    invalid("POST", BATCH, b'{"previewOnly":true,"items":[{"quantity":1,"quantity":1}]}')
    for bad_rows in ([head, {**tail, "quantity": 1000}], [head] * 1001):
        commit(bad_rows, 400, code="BATCH_SIZE_EXCEEDED")
    call("POST", bpath + "/copies", 400, {**copy_body, "quantity": 1001}, code="BATCH_SIZE_EXCEEDED")
    require(inventory(aid) == "2:2" and inventory(bid) == "0:0", "invalid batch changed inventory")
    run.passed("API-17 invalid second records, source line recovery, duplicate JSON, 1001-row and quantity limits")

    # Exact transfer lengths include UTF-8 multi-byte characters. Both request framings use the real server.
    payload = json.dumps({"previewOnly": True, "items": [head, tail]}, ensure_ascii=False).encode()
    for chunked in (False, True):
        for size in (655359, 655360):
            require(call("POST", BATCH, 200, payload.ljust(size), chunked=chunked) ==
                    {"recordCount": 2, "totalCopies": 2}, "batch body boundary")
        call("POST", BATCH, 413, payload.ljust(655361), chunked=chunked, code="PAYLOAD_TOO_LARGE")
        call("PUT", category_path, 200, json.dumps({"categoryName": new_name}).encode().ljust(16384),
             chunked=chunked)
        call("PUT", category_path, 413, b" " * 16385, chunked=chunked, code="PAYLOAD_TOO_LARGE")
    full_rows = [row(aid, 1, "架" * 80, i + 1) for i in range(1000)]
    require(preview(full_rows) == {"recordCount": 1000, "totalCopies": 1000}, "1000-record preview")
    require(preview([head, row(tid, 1, "旧架", 8)])["totalCopies"] == 2, "valid preview")
    require(call("DELETE", tpath) == {"ok": True}, "delete unused book")
    check_missing("GET", tpath)
    ensure_issue(commit([head, row(tid, 1, "旧架", 8)], 400, code="INVALID_BATCH"), "bookId", 8)
    require(inventory(aid) == "2:2" and inventory(bid) == "0:0", "preview or missing target wrote")
    run.passed("API-16 fixed/chunked 640 KiB and 16 KiB boundaries, 1000 lines, revalidate after deletion")

    verify_rollback(run, tag, cid, aid, bid, call, inventory, preview, commit, row, ensure_issue)

    items = [row(bid, 500, tail["shelfLocation"], 2), row(aid, 400, "后排", 4), row(bid, 100, "四楼", 5)]
    require(preview(items) == {"recordCount": 3, "totalCopies": 1000}, "1000-copy preview")
    require(inventory(aid) == "2:2" and inventory(bid) == "0:0", "preview wrote")
    copies = commit(items)["copies"]
    expected = [(item["bookId"], item["shelfLocation"]) for item in items for _ in range(item["quantity"])]
    require([(c["bookId"], c["shelfLocation"]) for c in copies] == expected and
            len(set(c["copyId"] for c in copies)) == 1000 and all(not c["isBorrowed"] for c in copies),
            "cross-book creation order and content")
    require(inventory(aid) == "402:402" and inventory(bid) == "600:600", "1000 copies in SQL")
    require(call("GET", bpath + "/copies?isBorrowed=false&page=6&pageSize=100")["items"] == copies[-100:],
            "last 100 copies query and location")
    require(call("GET", apath, key=reader)["availableCopies"] == 402, "reader sees latest stock")
    run.passed("BR-011 atomic 500 + 400 + 100 copies, repeated BookID, quoted multiline UTF-8 preserved")

    # Only remove the exact unused objects this run owns. Keep the successful batch for independent inspection.
    scratch = call("POST", CATEGORIES, 201, {"categoryName": unique + " 临时"})
    temporary = f"{CATEGORIES}/{scratch['bookCategoryId']}"
    require(call("DELETE", temporary) == {"ok": True}, "delete unused category")
    check_missing("GET", temporary)
    require(run.sql("""SELECT COUNT(*) FROM dbo.BookCopies c WHERE c.IsBorrowed <>
                CASE WHEN EXISTS (SELECT 1 FROM dbo.Loans l WHERE l.CopyID=c.CopyID
                   AND l.LoanStatus='BORROWED') THEN 1 ELSE 0 END""") == "0", "inventory consistency")
    call("POST", LOGOUT, key=reader)
    call("POST", LOGOUT)
    run.passed("FR-002 delete unused category, stock vs active loans, logout")
    run.log(f"Retained test catalog category={cid}, books={aid}/{bid} (402/600 copies)")


def verify_rollback(run, tag, cid, aid, bid, call, inventory, preview, commit, row, ensure_issue):
    # The trigger can fault only an insert from this run and only after the prior write is visible.
    # Check the exact native error generated by each request. Other deletes also raise 547.
    server_log = run.folder / f"server_{run.starts}.txt"

    def occurrences(native):
        suffix = f" native={native}"
        return sum(line.startswith("ODBC op=2 ") and line.endswith(suffix)
                   for line in server_log.read_text(encoding="utf8").splitlines())

    trigger = "TR_Books_Test_" + tag
    before, fault, initial = [name + tag for name in ("before", "fault", "initial")]
    title = "Title" + tag
    sql = f"""CREATE TRIGGER dbo.{trigger} ON dbo.BookCopies AFTER INSERT AS
              BEGIN
                SET NOCOUNT ON;
                IF (SELECT COUNT(*) FROM inserted i JOIN dbo.Books b ON b.BookID=i.BookID
                    WHERE b.Title=N'{title}' AND i.ShelfLocation=N'{initial}') = 2
                    THROW 51634, 'Books test initial copy failure', 1;
                IF EXISTS(SELECT 1 FROM inserted WHERE BookID={bid} AND ShelfLocation=N'{fault}')
                    AND (SELECT COUNT(*) FROM dbo.BookCopies WHERE BookID={aid} AND ShelfLocation=N'{before}') = 2
                BEGIN
                    UPDATE c SET ShelfLocation=N'' FROM dbo.BookCopies c JOIN inserted i ON c.CopyID=i.CopyID;
                END
              END"""
    rows = [row(aid, 2, before, 2), row(bid, 1, fault, 7)]
    require(preview(rows) == {"recordCount": 2, "totalCopies": 3}, "rollback preview")
    run.sql("EXEC(N'" + sql.replace("'", "''") + "');")
    try:
        initial_before = occurrences(51634)
        require(initial_before == 0, "initial fault code not unique")
        call("POST", BOOKS, 500, {"bookCategoryId": cid, "title": title, "author": "A", "publisher": None,
                                   "isbn": None, "initialCopies": {"quantity": 2, "shelfLocation": initial}},
             code="INTERNAL_ERROR")
        initial_after = occurrences(51634)
        require(initial_after == initial_before + 1, "missing initial AFTER INSERT 51634 diagnostic")
        require(run.sql(f"SELECT COUNT(*) FROM dbo.Books WHERE Title=N'{title}'") == "0" and
                run.sql(f"SELECT COUNT(*) FROM dbo.BookCopies WHERE ShelfLocation=N'{initial}'") == "0",
                "initial book or copies survived failure")
        batch_before = occurrences(547)
        ensure_issue(commit(rows, 400, code="INVALID_BATCH"), "shelfLocation", 7)
        batch_after = occurrences(547)
        require(batch_after == batch_before + 1, "missing second-row CK_BookCopies_Location 547 diagnostic")
        run.log(f"IT-08 initial native 51634 {initial_before}->{initial_after}, "
                f"second record native 547 {batch_before}->{batch_after}")
        require(inventory(aid) == "2:2" and inventory(bid) == "0:0", "first write not rolled back")
        require(run.sql(f"SELECT COUNT(*) FROM dbo.BookCopies WHERE ShelfLocation IN (N'{before}',N'{fault}')")
                == "0", "partial rows after rollback")
    finally:
        run.sql(f"DROP TRIGGER dbo.{trigger};")
    require(run.sql(f"SELECT COUNT(*) FROM sys.triggers WHERE name=N'{trigger}'") == "0", "test trigger left")
    run.passed("IT-08 AFTER INSERT 51634 and 547, initial book and second-row writes roll back, test trigger removed")


if __name__ == "__main__":
    main("Books", exercise)
