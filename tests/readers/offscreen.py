"""Real offscreen Qt test. Run via run_offscreen.ps1 after building with LIBRARY_READER_OFFSCREEN_TEST."""
import json
import re
import secrets
import subprocess
import uuid

from business_support import ADMIN, HEALTH, main, require


def exercise(run):
    require(run.db == "LibrarySystem_Test_Readers" and run.args.suite == "gui", "reader UI fixture only")
    binary = run.build / "tests/readers" / run.args.configuration / "reader_ui_test.exe"
    require(binary.exists(), "build reader_ui_test first")
    suffix = uuid.uuid4().hex[:12]
    category = "研修班" + suffix
    number = "000" + suffix
    value = secrets.token_urlsafe(24)

    def drive(cleanup):
        options = {"folder": str(run.folder), "port": run.port, "account": run.inputs[ADMIN], "input": value,
                   "cleanup": cleanup, "category": category, "number": number}
        process = subprocess.run([binary], input=json.dumps(options).encode(), capture_output=True,
                                 timeout=100, creationflags=subprocess.CREATE_NO_WINDOW)
        output = process.stdout + process.stderr
        require(all(item.encode() not in output for item in [value, *run.inputs.values()]), "private output")
        if process.returncode:
            stage = re.search(rb"UI case failed: ([a-zA-Z0-9_ /-]+)", output)
            raise AssertionError("Qt offscreen failed at " + (stage[1].decode() if stage else str(process.returncode)))

    # Enough independent categories to force the target onto the second or a later API page.
    # Preserve the exact generated keys so finally only removes this test's auxiliary, unused rows.
    prefix = "翻页测试" + suffix
    ids = run.sql(f"""
        INSERT INTO dbo.ReaderCategories(CategoryName,MaxBorrowCount,BorrowPeriodDays)
        OUTPUT inserted.ReaderCategoryID
        SELECT TOP(101) CONCAT(N'{prefix}',ROW_NUMBER() OVER(ORDER BY object_id)),1,1 FROM sys.all_objects;
    """).split()
    require(len(set(ids)) == len(ids) == 101 and all(i.isdigit() for i in ids), "missing pagination fixtures")
    try:
        drive(False)
        result = run.sql(f"""SELECT COUNT(*) FROM dbo.Readers r JOIN dbo.Accounts a ON a.ReaderID=r.ReaderID
            JOIN dbo.ReaderCategories c ON c.ReaderCategoryID=r.ReaderCategoryID
            WHERE r.ReaderNumber=N'{number}' AND a.LoginName=r.ReaderNumber AND r.DisplayName=N'顾筱言'
            AND a.RoleCode='READER' AND r.IsActive=0 AND a.IsEnabled=1 AND c.CategoryName=N'{category}'
            AND c.MaxBorrowCount=2 AND c.BorrowPeriodDays=14""")
        require(result == "1", "GUI did not persist both edits")
        key = run.login(number, value)
        run.call("GET", HEALTH, 200, key=key)
        run.passed("RUI-01 offscreen category and reader CRUD, >100 choices, SQL edits and real login")
        drive(True)
        require(run.sql(f"""SELECT (SELECT COUNT(*) FROM dbo.Readers WHERE ReaderNumber=N'{number}')
           +(SELECT COUNT(*) FROM dbo.Accounts WHERE LoginName=N'{number}')
           +(SELECT COUNT(*) FROM dbo.ReaderCategories WHERE CategoryName=N'{category}')""") == "0",
                "GUI deletes did not remove both bindings and the category")
        run.call("GET", HEALTH, 401, key=key, code="UNAUTHENTICATED")
        run.passed("RUI-02 cancel, confirmed deletes, no orphan, session invalidated")
    finally:
        removed = run.sql(f"""DELETE FROM dbo.ReaderCategories WHERE ReaderCategoryID IN ({','.join(ids)})
            AND CategoryName LIKE N'{prefix}%' AND NOT EXISTS
            (SELECT 1 FROM dbo.Readers r WHERE r.ReaderCategoryID=dbo.ReaderCategories.ReaderCategoryID);
            SELECT @@ROWCOUNT;""")
        require(removed == "101", "temporary page fixtures changed")


if __name__ == "__main__":
    main("Readers", exercise)
