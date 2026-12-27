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
    details = dict(readerNumber=number, bookGroup=category, readerGroup=group, title=title, created=created)
    require(run.sql(f"SELECT COUNT(*) FROM dbo.Accounts WHERE LoginName=N'{number}'") == "0", "test number taken")
    observed = []
    book = other = None

    def inventory():
        return run.sql(f"""SELECT CONCAT(TotalCopies,':',AvailableCopies,':',
            (SELECT TotalCopies FROM dbo.BookInventory WHERE BookID={other}))
            FROM dbo.BookInventory WHERE BookID={book}""")

    def check(event, output):
        nonlocal book, other
        observed.append(event)
        if event == "make_csv":
            book = int(run.sql(f"""SELECT b.BookID FROM dbo.Books b JOIN dbo.BookCategories k
                ON b.BookCategoryID=k.BookCategoryID WHERE b.Title=N'{title}' AND k.CategoryName=N'{category}'
                AND b.Author=N'林知行' AND b.ISBN IS NULL AND b.Publisher=N'山东大学出版社'"""))
            require(run.sql(f"""SELECT COUNT(*) FROM dbo.BookCopies WHERE BookID={book}
                        AND ShelfLocation IN (N'三楼 · A-03',N'三楼 · B-02')""") == "3", "location / book edit")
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
            require(inventory() == "3:3:0", "initial and quantity import")
        elif event == "preview":
            require(inventory() == "3:3:0", "CSV preview must not write")
        elif event == "imported":
            require(inventory() == "5:5:2", "CSV counts")
            require(run.sql(f"""SELECT COUNT(*) FROM dbo.BookCopies WHERE BookID={book}
                        AND ShelfLocation=N'三楼, "地方志"'""") == "1", "CSV escaped field")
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
            require(inventory() == ("5:4:2" if event.startswith("borrow_") else "5:5:2"), "stock " + event)
        run.passed("Qt + SQL " + event + " total:available:second=" + inventory())

    driver(run, "business", inputs=details, on_event=check)
    require(observed == ["make_csv", "preview", "imported", "borrow_return", "returned",
                         "borrow_cancel", "cancelled"], "Qt synchronization")
    required = set(("login admin book_categories books edit_book copies quantity_preview csv_preview "
                    "reader_categories readers new_reader reader catalog borrow current return cancel history "
                    "admin_loans duplicate empty_books loan_details").split())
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
        driver(run, "dropdowns", inputs=choices)
        run.passed("all pages compared to SQL totals, books=%d readers=%d" %
                   (choices["booksTotal"], choices["readersTotal"]))
    finally:
        run.sql(f"""BEGIN TRANSACTION;
            DELETE dbo.BookCategories WHERE CategoryName LIKE N'{prefix}%';
            IF @@ROWCOUNT<>103 THROW 51982,'Unexpected test options',1;
            DELETE dbo.ReaderCategories WHERE CategoryName LIKE N'{prefix}%';
            IF @@ROWCOUNT<>103 THROW 51983,'Unexpected test options',1;
            COMMIT;""")


if __name__ == "__main__":
    main("BusinessE2E", exercise)
