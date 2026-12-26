-- 仅验收隔离的 R1 副本。先在同一会话按物理设计准备两张临时证据表。
-- 不读取当前读者类别来推断历史，不修改已有账户、旧字段或状态，不删除数据。
SET NOCOUNT ON;
SET XACT_ABORT ON;
SET ANSI_NULLS ON;
SET ANSI_PADDING ON;
SET ANSI_WARNINGS ON;
SET ARITHABORT ON;
SET CONCAT_NULL_YIELDS_NULL ON;
SET QUOTED_IDENTIFIER ON;
SET NUMERIC_ROUNDABORT OFF;

IF DB_ID()<=4 OR DB_NAME() NOT LIKE N'LibrarySystem[_]Test[_]R2A[_]Migration%'
    OR NOT EXISTS (SELECT 1 FROM sys.extended_properties WHERE class=0
        AND name=N'LibrarySystemSchema' AND CONVERT(nvarchar(32),value)=N'round1')
    THROW 51200, N'只接受新建的 R1 迁移演练副本，禁止原库、未知版本或重放。', 1;
IF @@TRANCOUNT<>0 OR OBJECT_ID('tempdb..#CategoryRules') IS NULL
   OR OBJECT_ID('tempdb..#LoanEvidence') IS NULL
    THROW 51201, N'需要独立会话及完整的规则、历史来源表。', 1;

BEGIN TRY
    BEGIN TRANSACTION;
    -- 独占演练窗口。锁住基础事实，阻止核对后发生换行或新增。
    DECLARE @rows bigint;
    SELECT @rows=COUNT_BIG(*) FROM dbo.Readers WITH (TABLOCKX,HOLDLOCK);
    SELECT @rows=COUNT_BIG(*) FROM dbo.Accounts WITH (TABLOCKX,HOLDLOCK);
    SELECT @rows=COUNT_BIG(*) FROM dbo.ReaderCategories WITH (TABLOCKX,HOLDLOCK);
    SELECT @rows=COUNT_BIG(*) FROM dbo.BookCopies WITH (TABLOCKX,HOLDLOCK);
    SELECT @rows=COUNT_BIG(*) FROM dbo.Loans WITH (TABLOCKX,HOLDLOCK);
    IF EXISTS (SELECT 1 FROM dbo.Readers r WHERE NOT EXISTS
             (SELECT 1 FROM dbo.Accounts a WHERE a.ReaderID=r.ReaderID AND a.RoleCode='READER'))
       OR NOT EXISTS (SELECT 1 FROM dbo.Accounts WHERE RoleCode='ADMIN')
       OR EXISTS (SELECT 1 FROM dbo.BookCopies c WHERE c.IsBorrowed <>
             CASE WHEN EXISTS (SELECT 1 FROM dbo.Loans l WHERE l.CopyID=c.CopyID
                               AND l.LoanStatus='BORROWED') THEN 1 ELSE 0 END)
        THROW 51202, N'旧账户关系或库存需先人工核查，迁移不补造账户。', 1;

    IF EXISTS (SELECT 1 FROM dbo.ReaderCategories c FULL JOIN #CategoryRules m
               ON c.ReaderCategoryID=m.ReaderCategoryID AND c.CategoryName=m.CategoryName
               WHERE c.ReaderCategoryID IS NULL OR m.ReaderCategoryID IS NULL
                  OR NULLIF(TRIM(m.SourceNote),N'') IS NULL)
        OR EXISTS (SELECT ReaderCategoryID FROM #CategoryRules GROUP BY ReaderCategoryID HAVING COUNT(*)<>1)
        THROW 51203, N'规则来源缺失、重复或与旧类别不符。', 1;
    IF EXISTS (SELECT 1 FROM dbo.Loans l FULL JOIN #LoanEvidence e
               ON l.LoanID=e.LoanID AND l.CopyID=e.CopyID AND l.ReaderID=e.ReaderID
                  AND l.BorrowedAt=e.BorrowedAt
               WHERE l.LoanID IS NULL OR e.LoanID IS NULL
                  OR NULLIF(TRIM(e.SourceNote),N'') IS NULL)
        OR EXISTS (SELECT LoanID FROM #LoanEvidence GROUP BY LoanID HAVING COUNT(*)<>1)
        THROW 51204, N'历史证据缺失、重复或与借出事件不符，停止升级。', 1;

    ALTER TABLE dbo.ReaderCategories ADD MaxBorrowCount smallint NULL, BorrowPeriodDays smallint NULL;
    ALTER TABLE dbo.Loans ADD DueAt datetime2(3) NULL, ReaderCategorySnapshot nvarchar(60) NULL,
        BorrowPeriodDaysSnapshot smallint NULL;
    -- 新列须在 ALTER 之后再编译。来源表在外层会话创建，不拼接输入。
    EXEC sys.sp_executesql N'
        UPDATE c SET MaxBorrowCount=m.MaxBorrowCount,BorrowPeriodDays=m.BorrowPeriodDays
        FROM dbo.ReaderCategories c JOIN #CategoryRules m ON m.ReaderCategoryID=c.ReaderCategoryID;
        UPDATE l SET DueAt=e.DueAt,ReaderCategorySnapshot=e.ReaderCategorySnapshot,
                     BorrowPeriodDaysSnapshot=e.BorrowPeriodDaysSnapshot
        FROM dbo.Loans l JOIN #LoanEvidence e ON l.LoanID=e.LoanID;
        ALTER TABLE dbo.ReaderCategories ALTER COLUMN MaxBorrowCount smallint NOT NULL;
        ALTER TABLE dbo.ReaderCategories ALTER COLUMN BorrowPeriodDays smallint NOT NULL;
        ALTER TABLE dbo.Loans ALTER COLUMN DueAt datetime2(3) NOT NULL;
        ALTER TABLE dbo.Loans ALTER COLUMN ReaderCategorySnapshot nvarchar(60) NOT NULL;
        ALTER TABLE dbo.Loans ALTER COLUMN BorrowPeriodDaysSnapshot smallint NOT NULL;
        ALTER TABLE dbo.ReaderCategories WITH CHECK ADD
            CONSTRAINT CK_ReaderCategories_Max CHECK (MaxBorrowCount > 0),
            CONSTRAINT CK_ReaderCategories_Period CHECK (BorrowPeriodDays > 0);
        ALTER TABLE dbo.Loans WITH CHECK ADD
            CONSTRAINT CK_Loans_Terms CHECK (BorrowPeriodDaysSnapshot > 0
                AND LEN(TRIM(ReaderCategorySnapshot)) > 0),
            CONSTRAINT CK_Loans_Due CHECK (DATEDIFF_BIG(millisecond, BorrowedAt, DueAt)
                = CONVERT(bigint, BorrowPeriodDaysSnapshot) * 86400000),
            CONSTRAINT CK_Loans_CancelWindow CHECK (CancelledAt IS NULL OR
                DATEDIFF_BIG(millisecond, BorrowedAt, CancelledAt) BETWEEN 0 AND 600000);';
    CREATE INDEX IX_Loans_ActiveReader ON dbo.Loans(ReaderID) WHERE LoanStatus = 'BORROWED';
    -- 对直接 SQL 写入同样保护历史。多行 UPDATE 任一不合法则整句失败。
    EXEC(N'CREATE TRIGGER dbo.TR_Loans_PreserveHistory ON dbo.Loans
        AFTER UPDATE, DELETE AS
    BEGIN
        SET NOCOUNT ON;
        IF EXISTS (
            SELECT 1 FROM deleted d LEFT JOIN inserted i ON i.LoanID=d.LoanID
            WHERE i.LoanID IS NULL OR d.LoanStatus<>''BORROWED''
               OR i.LoanStatus NOT IN (''RETURNED'',''CANCELLED'')
               OR i.ReaderID<>d.ReaderID OR i.CopyID<>d.CopyID OR i.BorrowedAt<>d.BorrowedAt
               OR i.DueAt<>d.DueAt OR i.BorrowPeriodDaysSnapshot<>d.BorrowPeriodDaysSnapshot
               OR CONVERT(varbinary(120),i.ReaderCategorySnapshot)<>CONVERT(varbinary(120),d.ReaderCategorySnapshot)
        ) THROW 51012, ''Loan history and original terms cannot be changed or deleted.'', 1;
    END;');
    EXEC sys.sp_updateextendedproperty @name=N'LibrarySystemSchema',@value=N'round2a';
    COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    IF XACT_STATE()<>0 ROLLBACK TRANSACTION;
    THROW;
END CATCH;
