"""Real Windows Qt forms over loopback. Synchronize exact UI steps with separate SQL reads."""
import csv
import secrets
import uuid

from business_support import LOGOUT, main, require
from gui_cases import driver


def exercise(run):
    suffix = uuid.uuid4().hex[:6]
    number = "00" + str(secrets.randbelow(90000000) + 10000000)
    category = "数字人文 · " + suffix
    group = "联合培养 · " + suffix
    title = "城市与书的记忆 · " + suffix
    created = secrets.token_urlsafe(24)
    run.inputs[number] = created  # include in log leak checks, never in arguments or artifacts
    details = dict(tag=suffix, ambiguous="秦 · 01 · " + suffix, readerNumber=number, bookGroup=category, readerGroup=group, title=title, created=created)
    require(run.sql(f"SELECT COUNT(*) FROM dbo.Accounts WHERE LoginName=N'{number}'") == "0", "test number taken")
    observed = []
    book = other = scratch_id = old_session = new_session = None

    def inventory():
        return run.sql(f"""SELECT CONCAT(TotalCopies,':',AvailableCopies,':',
            (SELECT TotalCopies FROM dbo.BookInventory WHERE BookID={other}))
            FROM dbo.BookInventory WHERE BookID={book}""")

    def check(event, output):
        nonlocal book, other, scratch_id, old_session, new_session
        observed.append(event)
        if event in ("single_preview", "single", "twenty_preview", "twenty"):
            if book is None:
                book = int(run.sql(f"SELECT BookID FROM dbo.Books WHERE Title=N'{title}'"))
            expected = {"single_preview": 1, "single": 2, "twenty_preview": 2, "twenty": 22}[event]
            counts = run.sql(f"""SELECT CONCAT(COUNT(*),':',COUNT(DISTINCT CopyID))
                FROM dbo.BookCopies WHERE BookID={book}""")
            require(counts == f"{expected}:{expected}", "single/quantity SQL")
            run.passed(f"UI-03 {event} copies:distinct={counts}")
            return
        if event.startswith("scratch_"):
            number_a, number_b = "01" + number, "02" + number
            if event == "scratch_created":
                require(run.sql(f"""SELECT COUNT(*) FROM dbo.BookCategories
                    WHERE CategoryName=N'书目校订 · {suffix}'""") == "1", "category renamed")
                require(run.sql(f"""SELECT COUNT(*) FROM dbo.Books b JOIN dbo.BookCategories k
                    ON k.BookCategoryID=b.BookCategoryID WHERE b.Title=N'临时书目 · {suffix}'
                    AND k.CategoryName=N'{category}' AND b.Author=N'王文远'""") == "1", "reclassified title")
                scratch_id = int(run.sql(f"""SELECT r.ReaderID FROM dbo.Readers r
                    JOIN dbo.ReaderCategories k ON k.ReaderCategoryID=r.ReaderCategoryID
                    JOIN dbo.Accounts a ON a.ReaderID=r.ReaderID WHERE r.ReaderNumber=N'{number_a}'
                    AND a.LoginName=r.ReaderNumber AND a.IsEnabled=1 AND r.DisplayName=N'王群'
                    AND k.CategoryName=N'短期访问 · {suffix}' AND k.MaxBorrowCount=1 AND k.BorrowPeriodDays=8"""))
                old_session = run.login(number_a, created)
            elif event == "scratch_changed":
                require(run.sql(f"""SELECT COUNT(*) FROM dbo.Readers r
                    JOIN dbo.ReaderCategories k ON k.ReaderCategoryID=r.ReaderCategoryID
                    JOIN dbo.Accounts a ON a.ReaderID=r.ReaderID WHERE r.ReaderID={scratch_id}
                    AND r.ReaderNumber=N'{number_b}' AND a.LoginName=r.ReaderNumber AND a.IsEnabled=1
                    AND r.IsActive=0 AND r.DisplayName=N'王群芳' AND k.CategoryName=N'{group}'""") == "1",
                    "same ID and active account after number change")
                run.call("GET", "/api/health", 401, key=old_session, code="UNAUTHENTICATED")
                run.login(number_a, created, 401)
                new_session = run.login(number_b, created)
            else:
                require(event == "scratch_deleted", "unknown maintenance event")
                require(run.sql(f"""SELECT (SELECT COUNT(*) FROM dbo.Readers WHERE ReaderID={scratch_id})+
                    (SELECT COUNT(*) FROM dbo.Accounts WHERE ReaderID={scratch_id})+
                    (SELECT COUNT(*) FROM dbo.ReaderCategories WHERE CategoryName=N'短期访问 · {suffix}')+
                    (SELECT COUNT(*) FROM dbo.Books WHERE Title=N'临时书目 · {suffix}')+
                    (SELECT COUNT(*) FROM dbo.BookCategories WHERE CategoryName=N'书目校订 · {suffix}')""") == "0",
                    "deleted rows or orphaned accounts")
                run.call("GET", "/api/health", 401, key=new_session, code="UNAUTHENTICATED")
                run.login(number_b, created, 401)
            run.passed("UI-02 SQL and login cross-check " + event)
            return
        if event == "identical":
            # Legal names and identifiers can contain the display separator.
            key = run.login()
            try:
                rule = int(run.sql(f"SELECT ReaderCategoryID FROM dbo.ReaderCategories WHERE CategoryName=N'{group}'"))
                for flag, display, login in [(False, "秦 · 01", suffix), (True, "秦", "01 · " + suffix)]:
                    profile = dict(readerCategoryId=rule, readerNumber=login, displayName=display, isActive=True)
                    profile["initialPassword"] = created
                    row = run.call("POST", "/api/readers", 201, profile, key=key)
                    require(row["loginName"] == login, "duplicate reader label setup")
                    if not flag:
                        continue
                    principal = run.login(login, created)
                    loan = run.call("POST", "/api/loans", 201, {"bookId": book}, key=principal)
                    require(loan["readerId"] == row["readerId"], "ambiguous reader identity")
                    run.call("POST", f"/api/loans/{loan['loanId']}/return", 200, key=principal)
                    run.call("POST", LOGOUT, 200, key=principal)
                    require(run.sql(f"""SELECT COUNT(*) FROM dbo.Loans WHERE ReaderID={row['readerId']}
                        AND LoanStatus='RETURNED'""") == "1", "second reader must have one return")
            finally:
                run.call("POST", LOGOUT, 200, key=key)
            run.passed("REV-01 two matching display names, only second reader has one returned loan")
            return
        if event == "make_csv":
            book = int(run.sql(f"""SELECT b.BookID FROM dbo.Books b JOIN dbo.BookCategories k
                ON b.BookCategoryID=k.BookCategoryID WHERE b.Title=N'{title}' AND k.CategoryName=N'{category}'
                AND b.Author=N'林知行' AND b.ISBN IS NULL AND b.Publisher=N'山东大学出版社'"""))
            require(run.sql(f"""SELECT COUNT(*) FROM dbo.BookCopies WHERE BookID={book}
                        AND ShelfLocation IN (N'三楼 · A-03',N'三楼 · B-04')""") == "21", "location / book edit")
            key = run.login()
            try:
                group_id = run.call("GET", f"/api/books/{book}", 200, key=key)["bookCategoryId"]
                companion = dict(title="古城图志 · " + suffix, author="陈海川", bookCategoryId=group_id,
                                 publisher=None, isbn=None)
                other = run.call("POST", "/api/books", 201, companion, key=key)["bookId"]
            finally:
                run.call("POST", LOGOUT, 200, key=key)
            with (output / "copies.csv").open("w", newline="", encoding="utf-8-sig") as f:
                writer = csv.writer(f)
                writer.writerows([["BookID", "Quantity", "ShelfLocation"], [book, 1, '三楼, "地方志"'],
                                  [other, 2, "三楼 · C-12"], [book, 1, "三楼 · D-09"]])
            for path, item_a, item_b in [("thousand.csv", (book, 600), (other, 400)),
                                           ("invalid.csv", (book, 1), (2147483647, 1))]:
                with (output / path).open("w", newline="", encoding="utf-8") as f:
                    writer = csv.writer(f)
                    writer.writerows([["BookID", "Quantity", "ShelfLocation"], [*item_a, "资料室 · C-01"],
                                      [*item_b, "资料室 · C-02"]])
            require(inventory() == "21:21:0", "initial and quantity import")
        elif event == "preview":
            require(inventory() == "21:21:0", "CSV preview must not write")
        elif event == "imported":
            require(inventory() == "23:23:2", "CSV counts")
            require(run.sql(f"""SELECT COUNT(*) FROM dbo.BookCopies WHERE BookID={book}
                        AND ShelfLocation=N'三楼, "地方志"'""") == "1", "CSV escaped field")
        elif event == "bulk_preview":
            require(inventory() == "23:23:2", "bad input and 600+400 preview must not write")
        elif event == "bulk_imported":
            require(inventory() == "623:623:402", "large CSV totals")
            require(run.sql(f"""SELECT COUNT(DISTINCT CopyID) FROM dbo.BookCopies
                WHERE (BookID={book} AND ShelfLocation=N'资料室 · C-01')
                   OR (BookID={other} AND ShelfLocation=N'资料室 · C-02')""") == "1000", "1000 distinct copies")
        else:
            mapping = {"borrow_return": "1:0:0", "returned": "0:1:0",
                       "borrow_cancel": "1:1:0", "cancelled": "0:1:1"}
            require(event in mapping, "unexpected Qt event")
            counts = run.sql(f"""SELECT CONCAT(SUM(IIF(l.LoanStatus='BORROWED',1,0)),':',
                        SUM(IIF(l.LoanStatus='RETURNED',1,0)),':',SUM(IIF(l.LoanStatus='CANCELLED',1,0)))
                    FROM dbo.Loans l JOIN dbo.Readers r ON l.ReaderID=r.ReaderID
                    JOIN dbo.BookCopies c ON c.CopyID=l.CopyID JOIN dbo.Accounts a ON a.ReaderID=r.ReaderID
                    WHERE r.ReaderNumber=N'{number}' AND r.DisplayName=N'程书宁' AND r.IsActive=1
                    AND a.LoginName=r.ReaderNumber AND a.IsEnabled=1 AND a.PasswordHash IS NOT NULL
                    AND c.BookID={book} AND l.ReaderCategorySnapshot=N'{group}' AND l.BorrowPeriodDaysSnapshot=21
                    AND DATEADD(day,21,l.BorrowedAt)=l.DueAt""")
            require(counts == mapping[event], "SQL loan status and UTC terms " + event)
            require(inventory() == ("623:622:402" if event.startswith("borrow_") else "623:623:402"), "stock " + event)
        run.passed("Qt + SQL " + event + " total:available:second=" + inventory())

    driver(run, "business", inputs=details, on_event=check)
    require(observed == ["single_preview", "single", "twenty_preview", "twenty", "make_csv", "preview",
                         "imported", "bulk_preview", "bulk_imported", "scratch_created", "scratch_changed",
                         "scratch_deleted", "borrow_return", "returned", "borrow_cancel", "cancelled", "identical"],
            "Qt synchronization")
    required = set(("login admin book_categories books edit_book copies quantity_preview csv_preview "
                    "reader_categories readers new_reader reader catalog borrow current return cancel history "
                    "admin_loans duplicate empty_books loan_details csv_error csv_thousand reader_inactive").split())
    actual = {p.stem for p in (run.folder / "business").glob("*.png") if p.stat().st_size > 1500}
    require(actual >= required, "Qt evidence incomplete")
    run.passed(f"GUI {len(actual)} real window captures and independent SQL checks")

    # Scope synthetic options to this exact random run. No existing books or readers use the temporary choices.
    prefix = "分组选项-" + uuid.uuid4().hex + "-"
    require(run.sql(f"""SELECT (SELECT COUNT(*) FROM dbo.BookCategories WHERE CategoryName LIKE N'{prefix}%')+
                (SELECT COUNT(*) FROM dbo.ReaderCategories WHERE CategoryName LIKE N'{prefix}%')""") == "0",
            "category prefix already used")
    run.sql(f"""BEGIN TRANSACTION;
        INSERT dbo.BookCategories(CategoryName) SELECT CONCAT(N'{prefix}',value) FROM GENERATE_SERIES(1,103);
        INSERT dbo.ReaderCategories(CategoryName,MaxBorrowCount,BorrowPeriodDays)
            SELECT CONCAT(N'{prefix}',value),2,14 FROM GENERATE_SERIES(1,103);
        COMMIT;""")
    try:
        choices = dict(bookGroup=prefix+"103", readerGroup=prefix+"103",
                       booksTotal=int(run.sql("SELECT COUNT(*) FROM dbo.BookCategories")),
                       readersTotal=int(run.sql("SELECT COUNT(*) FROM dbo.ReaderCategories")))
        # Each editor selects the last temporary option and cancels. Check both the reopened
        # form and the exact SQL bindings so a stale UI cannot conceal an unintended update.
        bindings = """SELECT 'B',BookID,BookCategoryID FROM dbo.Books
                     UNION ALL SELECT 'R',ReaderID,ReaderCategoryID FROM dbo.Readers ORDER BY 1,2"""
        before = run.sql(bindings)
        require(bool(before), "missing category bindings")
        driver(run, "dropdowns", inputs=choices)
        require(run.sql(bindings) == before, "cancelled editor changed category binding")
        run.passed("all pages and unchanged SQL bindings, books=%d readers=%d" %
                   (choices["booksTotal"], choices["readersTotal"]))
    finally:
        run.sql(f"""BEGIN TRANSACTION;
            DELETE dbo.BookCategories WHERE CategoryName LIKE N'{prefix}%';
            IF @@ROWCOUNT<>103 THROW 51982,'Unexpected test options',1;
            DELETE dbo.ReaderCategories WHERE CategoryName LIKE N'{prefix}%';
            IF @@ROWCOUNT<>103 THROW 51983,'Unexpected test options',1;
            COMMIT;""")

    from integration.qt_relay import check_transitions
    check_transitions(run, driver)


if __name__ == "__main__":
    main("BusinessE2E", exercise)
