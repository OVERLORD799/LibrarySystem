-- SQL Server 2022. The course installer supplies a read-only session key
-- for the GUID of the database it just created and owns the outer transaction.
SET NOCOUNT ON;
SET XACT_ABORT ON;
SET ANSI_NULLS ON;
SET ANSI_PADDING ON;
SET ANSI_WARNINGS ON;
SET ARITHABORT ON;
SET CONCAT_NULL_YIELDS_NULL ON;
SET QUOTED_IDENTIFIER ON;
SET NUMERIC_ROUNDABORT OFF;

IF (DB_NAME() NOT IN (N'LibrarySystem_Dev',N'LibrarySystem_Test_Integration',N'LibrarySystem_Test_R5_Activation',
        N'LibrarySystem_Test_Books',N'LibrarySystem_Test_Readers',N'LibrarySystem_Test_Loans',N'LibrarySystem_Test_BusinessE2E')
    AND DB_NAME() NOT LIKE N'LibrarySystem[_]Test[_]R2B[_]Regression%'
    AND NOT (DB_NAME()=N'LibrarySystem' AND @@TRANCOUNT=1 AND EXISTS (
        SELECT 1 FROM sys.database_recovery_status
        WHERE database_id=DB_ID() AND database_guid=TRY_CONVERT(uniqueidentifier,SESSION_CONTEXT(N'LibrarySystemFreshR5'))
    ))) OR DB_ID() <= 4
    THROW 51000, N'未选择允许的新装数据库。', 1;
IF EXISTS (SELECT 1 FROM sys.objects WHERE is_ms_shipped = 0)
    THROW 51001, N'数据库非空，停止建表。', 1;

BEGIN TRY
    BEGIN TRANSACTION;

    CREATE TABLE dbo.BookCategories (
        BookCategoryID int IDENTITY(1,1) NOT NULL CONSTRAINT PK_BookCategories PRIMARY KEY,
        CategoryName nvarchar(60) NOT NULL CONSTRAINT UQ_BookCategories_Name UNIQUE,
        CONSTRAINT CK_BookCategories_Name CHECK (LEN(TRIM(CategoryName)) > 0)
    );

    CREATE TABLE dbo.Books (
        BookID int IDENTITY(1,1) NOT NULL CONSTRAINT PK_Books PRIMARY KEY,
        BookCategoryID int NOT NULL,
        Title nvarchar(200) NOT NULL,
        Author nvarchar(120) NOT NULL,
        Publisher nvarchar(120) NULL,
        ISBN varchar(13) COLLATE Latin1_General_100_BIN2 NULL,
        CONSTRAINT FK_Books_Category FOREIGN KEY (BookCategoryID)
            REFERENCES dbo.BookCategories(BookCategoryID) ON DELETE NO ACTION,
        CONSTRAINT CK_Books_Text CHECK (LEN(TRIM(Title)) > 0 AND LEN(TRIM(Author)) > 0
            AND (Publisher IS NULL OR LEN(TRIM(Publisher)) > 0)),
        CONSTRAINT CK_Books_ISBN CHECK (ISBN IS NULL OR
            (DATALENGTH(ISBN) = 13 AND ISBN NOT LIKE '%[^0-9]%') OR
            (DATALENGTH(ISBN) = 10 AND LEFT(ISBN, 9) NOT LIKE '%[^0-9]%'
             AND RIGHT(ISBN, 1) LIKE '[0-9X]'))
    );
    CREATE UNIQUE INDEX UX_Books_ISBN ON dbo.Books(ISBN) WHERE ISBN IS NOT NULL;
    CREATE INDEX IX_Books_Category_Title ON dbo.Books(BookCategoryID, Title);

    CREATE TABLE dbo.BookCopies (
        CopyID int IDENTITY(1,1) NOT NULL CONSTRAINT PK_BookCopies PRIMARY KEY,
        BookID int NOT NULL,
        ShelfLocation nvarchar(80) NOT NULL,
        IsBorrowed bit NOT NULL CONSTRAINT DF_BookCopies_IsBorrowed DEFAULT (0),
        CONSTRAINT FK_BookCopies_Book FOREIGN KEY (BookID)
            REFERENCES dbo.Books(BookID) ON DELETE NO ACTION,
        CONSTRAINT CK_BookCopies_Location CHECK (LEN(TRIM(ShelfLocation)) > 0)
    );
    CREATE INDEX IX_BookCopies_Allocation ON dbo.BookCopies(BookID, IsBorrowed, CopyID);

    CREATE TABLE dbo.ReaderCategories (
        ReaderCategoryID int IDENTITY(1,1) NOT NULL CONSTRAINT PK_ReaderCategories PRIMARY KEY,
        CategoryName nvarchar(60) NOT NULL CONSTRAINT UQ_ReaderCategories_Name UNIQUE,
        MaxBorrowCount smallint NOT NULL,
        BorrowPeriodDays smallint NOT NULL,
        CONSTRAINT CK_ReaderCategories_Max CHECK (MaxBorrowCount > 0),
        CONSTRAINT CK_ReaderCategories_Period CHECK (BorrowPeriodDays > 0),
        CONSTRAINT CK_ReaderCategories_Name CHECK (LEN(TRIM(CategoryName)) > 0)
    );

    CREATE TABLE dbo.Readers (
        ReaderID int IDENTITY(1,1) NOT NULL CONSTRAINT PK_Readers PRIMARY KEY,
        ReaderCategoryID int NOT NULL,
        ReaderNumber nvarchar(32) NOT NULL CONSTRAINT UQ_Readers_Number UNIQUE,
        DisplayName nvarchar(80) NOT NULL,
        IsActive bit NOT NULL CONSTRAINT DF_Readers_IsActive DEFAULT (1),
        CONSTRAINT FK_Readers_Category FOREIGN KEY (ReaderCategoryID)
            REFERENCES dbo.ReaderCategories(ReaderCategoryID) ON DELETE NO ACTION,
        CONSTRAINT CK_Readers_Text CHECK (LEN(TRIM(ReaderNumber)) > 0 AND LEN(TRIM(DisplayName)) > 0)
    );
    CREATE INDEX IX_Readers_Category ON dbo.Readers(ReaderCategoryID, ReaderID);

    CREATE TABLE dbo.Accounts (
        AccountID int IDENTITY(1,1) NOT NULL CONSTRAINT PK_Accounts PRIMARY KEY,
        LoginName nvarchar(64) NOT NULL CONSTRAINT UQ_Accounts_Login UNIQUE,
        RoleCode varchar(6) COLLATE Latin1_General_100_BIN2 NOT NULL,
        ReaderID int NULL,
        PasswordHash varchar(255) NULL,
        IsEnabled bit NOT NULL CONSTRAINT DF_Accounts_IsEnabled DEFAULT (0),
        CONSTRAINT FK_Accounts_Reader FOREIGN KEY (ReaderID)
            REFERENCES dbo.Readers(ReaderID) ON DELETE NO ACTION,
        CONSTRAINT CK_Accounts_Login CHECK (LEN(TRIM(LoginName)) > 0),
        CONSTRAINT CK_Accounts_Role CHECK (
            (RoleCode = 'ADMIN' AND DATALENGTH(RoleCode) = 5 AND ReaderID IS NULL) OR
            (RoleCode = 'READER' AND ReaderID IS NOT NULL)),
        CONSTRAINT CK_Accounts_Credential CHECK (
            (IsEnabled = 0 AND PasswordHash IS NULL) OR
            (PasswordHash IS NOT NULL AND LEN(TRIM(PasswordHash)) > 0))
    );
    CREATE UNIQUE INDEX UX_Accounts_Reader ON dbo.Accounts(ReaderID) WHERE ReaderID IS NOT NULL;

    CREATE TABLE dbo.Loans (
        LoanID int IDENTITY(1,1) NOT NULL CONSTRAINT PK_Loans PRIMARY KEY,
        ReaderID int NOT NULL,
        CopyID int NOT NULL,
        LoanStatus varchar(9) COLLATE Latin1_General_100_BIN2 NOT NULL
            CONSTRAINT DF_Loans_Status DEFAULT ('BORROWED'),
        BorrowedAt datetime2(3) NOT NULL CONSTRAINT DF_Loans_BorrowedAt DEFAULT (SYSUTCDATETIME()),
        ReturnedAt datetime2(3) NULL,
        CancelledAt datetime2(3) NULL,
        DueAt datetime2(3) NOT NULL,
        ReaderCategorySnapshot nvarchar(60) NOT NULL,
        BorrowPeriodDaysSnapshot smallint NOT NULL,
        CONSTRAINT CK_Loans_Terms CHECK (BorrowPeriodDaysSnapshot > 0
            AND LEN(TRIM(ReaderCategorySnapshot)) > 0),
        CONSTRAINT CK_Loans_Due CHECK (DATEDIFF_BIG(millisecond, BorrowedAt, DueAt)
            = CONVERT(bigint, BorrowPeriodDaysSnapshot) * 86400000),
        CONSTRAINT CK_Loans_CancelWindow CHECK (CancelledAt IS NULL OR
            DATEDIFF_BIG(millisecond, BorrowedAt, CancelledAt) BETWEEN 0 AND 600000),
        CONSTRAINT FK_Loans_Reader FOREIGN KEY (ReaderID)
            REFERENCES dbo.Readers(ReaderID) ON DELETE NO ACTION,
        CONSTRAINT FK_Loans_Copy FOREIGN KEY (CopyID)
            REFERENCES dbo.BookCopies(CopyID) ON DELETE NO ACTION,
        CONSTRAINT CK_Loans_StateTimes CHECK (
            (LoanStatus = 'BORROWED' AND DATALENGTH(LoanStatus) = 8
             AND ReturnedAt IS NULL AND CancelledAt IS NULL) OR
            (LoanStatus = 'RETURNED' AND DATALENGTH(LoanStatus) = 8
             AND ReturnedAt IS NOT NULL AND ReturnedAt >= BorrowedAt AND CancelledAt IS NULL) OR
            (LoanStatus = 'CANCELLED' AND CancelledAt IS NOT NULL
             AND CancelledAt >= BorrowedAt AND ReturnedAt IS NULL))
    );
    CREATE UNIQUE INDEX UX_Loans_ActiveCopy ON dbo.Loans(CopyID) WHERE LoanStatus = 'BORROWED';
    CREATE INDEX IX_Loans_ActiveReader ON dbo.Loans(ReaderID) WHERE LoanStatus = 'BORROWED';
    CREATE INDEX IX_Loans_Reader_History ON dbo.Loans(ReaderID, LoanID DESC)
        INCLUDE (CopyID, LoanStatus, BorrowedAt, ReturnedAt, CancelledAt);
    CREATE INDEX IX_Loans_Copy_History ON dbo.Loans(CopyID, LoanID DESC)
        INCLUDE (ReaderID, LoanStatus);

    -- CREATE VIEW 必须在单独的批次中执行；动态文本固定，不接收外部输入。
    EXEC(N'CREATE VIEW dbo.BookInventory AS
        SELECT b.BookID, COUNT(c.CopyID) AS TotalCopies,
               COUNT(CASE WHEN c.IsBorrowed = 0 THEN 1 END) AS AvailableCopies
        FROM dbo.Books AS b
        LEFT JOIN dbo.BookCopies AS c ON c.BookID = b.BookID
        GROUP BY b.BookID;');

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

    EXEC sys.sp_addextendedproperty @name=N'LibrarySystemSchema', @value=N'round2a';
    COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    IF XACT_STATE() <> 0 ROLLBACK TRANSACTION;
    THROW;
END CATCH;
