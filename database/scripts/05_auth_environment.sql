-- 只接受本轮安装入口刚创建的、尚未设置凭据的独立样例。不迁移或改名历史账户。
SET NOCOUNT ON;
SET XACT_ABORT ON;
SET ARITHABORT ON;
SET QUOTED_IDENTIFIER ON;
IF DB_NAME() NOT IN (N'LibrarySystem_Dev',N'LibrarySystem_Test_Integration',N'LibrarySystem_Test_R5_Activation',
        N'LibrarySystem_Test_Books',N'LibrarySystem_Test_Readers',N'LibrarySystem_Test_Loans',N'LibrarySystem_Test_BusinessE2E')
    OR NOT EXISTS (SELECT 1 FROM sys.extended_properties WHERE class=0
        AND name=N'LibrarySystemSchema' AND CONVERT(nvarchar(32),value)=N'round2a')
    OR NOT EXISTS (SELECT 1 FROM sys.extended_properties WHERE class=0
        AND name=N'LibrarySystemFixture' AND CONVERT(nvarchar(32),value)=N'round2a-seed')
    OR COL_LENGTH(N'dbo.Accounts', N'AccountVersion') IS NOT NULL
    THROW 51200, N'非新建认证环境，停止。', 1;

BEGIN TRY
    BEGIN TRANSACTION;
    IF (SELECT COUNT(*) FROM dbo.Accounts WITH (UPDLOCK,HOLDLOCK))<>5
        OR EXISTS (SELECT 1 FROM dbo.Accounts WHERE IsEnabled=1 OR PasswordHash IS NOT NULL)
        OR NOT EXISTS (SELECT 1 FROM dbo.Accounts WHERE AccountID=1 AND LoginName=N'demo.admin'
                       AND RoleCode='ADMIN' AND ReaderID IS NULL)
        OR (SELECT COUNT(*) FROM dbo.Readers)<>4 OR (SELECT COUNT(*) FROM dbo.Loans)<>8
        OR (SELECT COUNT(*) FROM dbo.Accounts a JOIN dbo.Readers r ON r.ReaderID=a.ReaderID
            WHERE a.LoginName=r.ReaderNumber AND r.ReaderNumber=CONCAT(N'R00',r.ReaderID)
                AND r.ReaderID BETWEEN 1 AND 4 AND a.RoleCode='READER')<>4
        THROW 51201, N'账户或样例与新装数据不一致。', 1;

    -- 版本由 SQL Server 自动维护，禁用再启用、改名再改回亦无法复用旧会话。
    ALTER TABLE dbo.Accounts ADD AccountVersion rowversion NOT NULL;
    UPDATE dbo.Readers SET ReaderNumber=CASE ReaderID WHEN 1 THEN N'0001' ELSE N'读者乙' END
        WHERE ReaderID IN (1,2);
    IF @@ROWCOUNT<>2 THROW 51202, N'样例读者数量错误。', 1;
    UPDATE a SET LoginName=r.ReaderNumber FROM dbo.Accounts a
        JOIN dbo.Readers r ON r.ReaderID=a.ReaderID WHERE r.ReaderID IN (1,2);
    IF @@ROWCOUNT<>2 THROW 51203, N'样例账户数量错误。', 1;

    DECLARE @fixture nvarchar(32)=CASE DB_NAME() WHEN N'LibrarySystem_Dev' THEN N'round2b-dev'
            WHEN N'LibrarySystem_Test_Integration' THEN N'round2b-integration'
            WHEN N'LibrarySystem_Test_R5_Activation' THEN N'activation-r5'
            ELSE N'business-'+LOWER(SUBSTRING(DB_NAME(),20,32)) END;
    EXEC sys.sp_updateextendedproperty @name=N'LibrarySystemSchema', @value=N'round2b';
    EXEC sys.sp_updateextendedproperty @name=N'LibrarySystemFixture', @value=@fixture;
    COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    IF XACT_STATE()<>0 ROLLBACK TRANSACTION;
    THROW;
END CATCH;
