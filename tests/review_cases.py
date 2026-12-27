"""R4 HTTP boundary matrix against the real server. Malformed writes use nonexistent IDs."""
import re
import secrets
import uuid
from urllib.parse import quote

from business_support import ADMIN, CHINESE, HEALTH, LOGIN, LOGOUT, main, require


def exercise(run):
    admin = run.login(ADMIN)
    # The first sample already holds its full 5/5 quota, so use the eligible second sample.
    reader = run.login(CHINESE)
    require(run.sql(f"""SELECT COUNT(*) FROM dbo.Readers AS r
             JOIN dbo.ReaderCategories AS c ON c.ReaderCategoryID=r.ReaderCategoryID
             WHERE r.ReaderNumber=N'{CHINESE}' AND r.IsActive=1 AND c.MaxBorrowCount>
             (SELECT COUNT(*) FROM dbo.Loans WHERE ReaderID=r.ReaderID AND LoanStatus='BORROWED')""") == "1",
            "missing-book control requires positive available quota")
    endpoints = [(method.upper(), re.sub(r"\{\w+\}", "2147483647", path), op)
                 for path, verbs in run.spec["paths"].items() for method, op in verbs.items()]
    require(len(endpoints) == 36 and all(op["x-implementation-status"] == "implemented"
                                        for _, _, op in endpoints), "complete R4 manifest")
    snapshot = """SELECT CONCAT((SELECT COUNT(*) FROM dbo.BookCategories),':',
                (SELECT COUNT(*) FROM dbo.Books),':',(SELECT COUNT(*) FROM dbo.BookCopies),':',
                (SELECT COUNT(*) FROM dbo.Readers),':',(SELECT COUNT(*) FROM dbo.ReaderCategories),':',
                (SELECT COUNT(*) FROM dbo.Accounts),':',(SELECT COUNT(*) FROM dbo.Loans),':',
                (SELECT COUNT(*) FROM dbo.BookCopies WHERE IsBorrowed=1))"""
    before = run.sql(snapshot)
    for chunked in (False, True):
        for method, path, op in endpoints:
            limit = 655360 if (method, path) == ("POST", "/api/copies/batch") else 16384
            require(op["x-max-body-bytes"] == limit, "budget")
            key = reader if op["x-permission"] == "owner" else admin
            # The empty object is invalid for every operation. Boundary requests must reach parsing,
            # exceedances must be rejected by the transport before identity or application handling.
            for size in (limit - 1, limit):
                run.call(method, path, 400, b"{}".ljust(size), key=key, chunked=chunked)
            run.call(method, path, 413, b"{}".ljust(limit + 1), chunked=chunked, code="PAYLOAD_TOO_LARGE")
        run.passed("API-16 all 36 operations below / at / above route-specific byte limit, " +
                   ("chunked" if chunked else "Content-Length"))
    # Controls reach an actual catalog read, preview, missing resource or duplicate constraint.
    # The only difference in each pair is the forbidden identity parameter.
    missing = 2147483647
    marker = uuid.uuid4().hex[:14]
    book_group = run.call("GET", "/api/book-categories", 200, key=admin)["items"][0]
    rule = run.call("GET", "/api/reader-categories", 200, key=admin)["items"][0]
    first_book = run.call("GET", "/api/books", 200, key=admin)["items"][0]
    book_fields = dict(bookCategoryId=missing, title="查询验证" + marker, author="辛文", publisher=None, isbn=None)
    profile = dict(readerNumber=marker, displayName="测试", readerCategoryId=missing, isActive=True)
    enrollment = dict(profile)
    enrollment["initialPassword"] = secrets.token_urlsafe(24)
    run.inputs[marker] = enrollment["initialPassword"]
    samples = {
        "createBookCategory": {"categoryName": book_group["categoryName"]},
        "updateBookCategory": {"categoryName": "分类" + marker},
        "createReaderCategory": dict(categoryName=rule["categoryName"], maxBorrowCount=2, borrowPeriodDays=14),
        "updateReaderCategory": dict(categoryName="类别" + marker, maxBorrowCount=2, borrowPeriodDays=14),
        "createBook": book_fields, "updateBook": book_fields, "createReader": enrollment, "updateReader": profile,
        "addCopies": dict(shelfLocation="东区", quantity=1),
        "updateCopy": dict(shelfLocation="东区"),
        "batchCopies": dict(previewOnly=True, items=[dict(bookId=first_book["bookId"], quantity=1,
                                                        shelfLocation="东区", sourceLine=2)]),
        "borrowBook": dict(bookId=missing)
    }
    require({op["operationId"] for _, path, op in endpoints if "requestBody" in op and path != LOGIN}
            == set(samples), "coverage of business request bodies")
    for method, path, op in endpoints:
        run.call(method, path, 415, b"{}", headers={"Content-Encoding": "gzip"}, code="UNSUPPORTED_MEDIA_TYPE")
        if path in (HEALTH, LOGIN, LOGOUT):
            continue
        operation = op["operationId"]
        body = samples.get(operation)
        run.call(method, path, 401, body, code="UNAUTHENTICATED")
        if op["x-permission"] != "catalog":
            wrong_role = admin if op["x-permission"] == "owner" else reader
            run.call(method, path, 403, body, key=wrong_role, code="FORBIDDEN")
        # All 33 authenticated business operations reject unknown query keys, including identity fields.
        actor = reader if op["x-permission"] == "owner" else admin
        expected = 404 if str(missing) in path or operation in ("createBook", "createReader", "borrowBook") else (
            409 if operation in ("createBookCategory", "createReaderCategory") else 200)
        run.call(method, path, expected, body, key=actor,
                 code={404: "NOT_FOUND", 409: "DUPLICATE"}.get(expected))
        run.call(method, path + "?accountId=1", 400, body, key=actor, code="INVALID_ARGUMENT")
    run.passed("unsupported encoding 36/36; anonymous and identity parameters rejected on 33 paired controls (valid bodies)")
    unique = quote("独立验证 + %_[] & " + uuid.uuid4().hex)
    for path in ("/api/book-categories", "/api/books", "/api/reader-categories", "/api/readers"):
        empty = run.call("GET", path + "?keyword=" + unique, 200, key=admin)
        require(empty == {"page": 1, "pageSize": 20, "total": 0, "items": []}, "empty keyword match")
        run.call("GET", path + "/2147483647", 404, key=admin, code="NOT_FOUND")
        last = run.call("GET", path + "?page=2147483647&pageSize=100", 200, key=admin)
        require(last["page"] == 2147483647 and last["total"] > 0 and not last["items"], "64-bit offset")
        for query in ("page=2147483648", "pageSize=0", "page=1&page=1", "keyword=%00", "keyword=%EE",
                      "keyword=%E3%80%80", "keyword=x&", "keyword=%41&%6beyword=A"):
            run.call("GET", path + "?" + query, 400, key=admin, code="INVALID_ARGUMENT")
    run.passed("API-18 four empty lists vs detail 404, INT_MAX pages, duplicate and malformed Unicode queries")
    run.call("POST", LOGOUT, 200, key=admin)
    run.call("POST", LOGOUT, 200, key=reader)
    require(run.sql(snapshot) == before, "invalid input caused persistent changes")
    run.passed("independent table and active stock counts unchanged")


if __name__ == "__main__":
    main("BusinessE2E", exercise)
