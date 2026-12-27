-- 结构之后、测试数据之前。只预置身份，不生成、替换、清除或启用任何凭据。
SET NOCOUNT ON;
SET XACT_ABORT ON;
SET ARITHABORT ON;
SET QUOTED_IDENTIFIER ON;
IF (DB_NAME() NOT IN (N'LibrarySystem_Dev',N'LibrarySystem_Test_Integration',N'LibrarySystem_Test_R5_Activation',
        N'LibrarySystem_Test_Books',N'LibrarySystem_Test_Readers',N'LibrarySystem_Test_Loans',N'LibrarySystem_Test_BusinessE2E')
    AND DB_NAME() NOT LIKE N'LibrarySystem[_]Test[_]R2B[_]Regression%') OR NOT EXISTS (
    SELECT 1 FROM sys.extended_properties WHERE class=0 AND name=N'LibrarySystemSchema'
        AND CONVERT(nvarchar(32), value)=N'round2a')
    THROW 51010, N'请先在新开发或测试库安装 R2-A 结构。', 1;

BEGIN TRY
    BEGIN TRANSACTION;
    -- 即使并行执行也不会创建第二个管理员。存在其他管理员时不再预置。
    IF NOT EXISTS (SELECT 1 FROM dbo.Accounts WITH (UPDLOCK,HOLDLOCK) WHERE RoleCode='ADMIN')
    BEGIN
        IF EXISTS (SELECT 1 FROM dbo.Accounts WHERE LoginName=N'demo.admin')
            THROW 51011, N'预留登录名已占用，禁止提权或覆盖。', 1;
        INSERT dbo.Accounts (LoginName, RoleCode, ReaderID, PasswordHash, IsEnabled)
            VALUES (N'demo.admin','ADMIN',NULL,NULL,0);
    END;
    COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    IF XACT_STATE() <> 0 ROLLBACK TRANSACTION;
    THROW;
END CATCH;
