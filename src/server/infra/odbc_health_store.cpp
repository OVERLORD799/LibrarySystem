#include "infra/odbc_health_store.hpp"
#include "infra/odbc.hpp"
#include <filesystem>

namespace library {
bool OdbcHealthStore::ping() const {
    try {
        odbc::Connection connection(config_);
        odbc::Statement query(connection);
        query.execute(L"SELECT DB_NAME(), CAST(1 AS int)");
        if (!query.next()) { return false; }
        const auto database = query.text(1);
        return database && query.number(2) == 1 &&
            _wcsicmp(std::filesystem::u8path(*database).c_str(), config_.name.c_str()) == 0;
    } catch (const odbc::Failure&) {
        return false;
    }
}

bool OdbcHealthStore::supportsBusiness() const {
    // 发布启动只读预检。保留 --probe 和 /api/health 的通用连接探测语义。
    try {
        odbc::Connection connection(config_);
        odbc::Statement query(connection);
        query.execute(LR"(
            SELECT DB_NAME(), CAST(1 AS int)
            WHERE EXISTS (SELECT 1 FROM sys.extended_properties WHERE class=0
                   AND name=N'LibrarySystemSchema' AND CONVERT(nvarchar(32),value)=N'round2b')
              AND COL_LENGTH(N'dbo.Accounts',N'AccountVersion')=8
              AND COL_LENGTH(N'dbo.Loans',N'BorrowPeriodDaysSnapshot')=2
              AND OBJECT_ID(N'dbo.BookInventory',N'V') IS NOT NULL
              AND HAS_PERMS_BY_NAME(N'dbo.BookInventory',N'OBJECT',N'SELECT')=1
              AND NOT EXISTS (
                SELECT 1 FROM (VALUES (N'dbo.Accounts'),(N'dbo.Readers'),(N'dbo.ReaderCategories'),
                                (N'dbo.Books'),(N'dbo.BookCopies'),(N'dbo.BookCategories'),(N'dbo.Loans')) t(tbl)
                WHERE OBJECT_ID(tbl,N'U') IS NULL
                   OR ISNULL(HAS_PERMS_BY_NAME(tbl,N'OBJECT',N'SELECT'),0)<>1
                   OR ISNULL(HAS_PERMS_BY_NAME(tbl,N'OBJECT',N'INSERT'),0)<>1
                   OR ISNULL(HAS_PERMS_BY_NAME(tbl,N'OBJECT',N'UPDATE'),0)<>1
                   OR (tbl<>N'dbo.Loans' AND ISNULL(HAS_PERMS_BY_NAME(tbl,N'OBJECT',N'DELETE'),0)<>1)
              ))");
        if (!query.next()) { return false; }
        const auto name = query.text(1);
        return name && _wcsicmp(std::filesystem::u8path(*name).c_str(), config_.name.c_str()) == 0;
    } catch (const odbc::Failure&) {
        return false;
    }
}
}  // namespace library
