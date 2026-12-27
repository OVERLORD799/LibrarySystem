#include "auth/sql_auth_store.hpp"
#include "infra/odbc.hpp"

namespace library::auth {
namespace {
// 两条查询共用同一投影，条件只能从程序内的常量选择。绑定读者不存在时拒绝建立身份。
constexpr wchar_t projection[] = LR"(
    SELECT a.AccountID,a.LoginName,a.RoleCode,r.ReaderID,a.IsEnabled,a.PasswordHash,
           CONVERT(varchar(18),CONVERT(binary(8),a.AccountVersion),1)
    FROM dbo.Accounts AS a
    LEFT JOIN dbo.Readers AS r ON a.ReaderID=r.ReaderID
    WHERE )";

constexpr wchar_t activate[] = LR"(
    UPDATE a WITH (UPDLOCK,HOLDLOCK)
    SET PasswordHash=?, IsEnabled=1
    FROM dbo.Accounts AS a
    WHERE a.AccountID=? AND a.IsEnabled=0 AND a.PasswordHash IS NULL
      AND DB_NAME() IN (N'LibrarySystem_Dev',N'LibrarySystem_Test_Integration',N'LibrarySystem_Test_R5_Activation',
        N'LibrarySystem_Test_Books',N'LibrarySystem_Test_Readers',N'LibrarySystem_Test_Loans',N'LibrarySystem_Test_BusinessE2E')
      AND EXISTS (SELECT 1 FROM sys.extended_properties WHERE class=0 AND name=N'LibrarySystemSchema'
                  AND CONVERT(nvarchar(32),value)=N'round2b')
      AND EXISTS (SELECT 1 FROM sys.extended_properties WHERE class=0 AND name=N'LibrarySystemFixture'
                  AND CONVERT(nvarchar(32),value)=CASE DB_NAME() WHEN N'LibrarySystem_Dev' THEN N'round2b-dev'
            WHEN N'LibrarySystem_Test_Integration' THEN N'round2b-integration'
            WHEN N'LibrarySystem_Test_R5_Activation' THEN N'activation-r5'
            ELSE N'business-'+LOWER(SUBSTRING(DB_NAME(),20,32)) END)
      AND )";
constexpr wchar_t adminOnly[] = LR"(
    a.AccountID=1 AND a.RoleCode='ADMIN' AND a.ReaderID IS NULL AND a.LoginName=N'demo.admin')";
constexpr wchar_t samplesOnly[] = LR"(
    a.RoleCode='READER' AND ((a.ReaderID=1 AND a.LoginName=N'0001')
                         OR (a.ReaderID=2 AND a.LoginName=N'读者乙'))
    AND EXISTS (SELECT 1 FROM dbo.Readers r WHERE r.ReaderID=a.ReaderID AND r.ReaderNumber=a.LoginName))";
}  // namespace

Result<Done> verifyWriter(odbc::Connection& connection, const Principal& actor) {
    if (actor.accountVersion.empty()) { return Failure{ErrorCode::unauthenticated}; }
    odbc::Statement query(connection);
    query.bindInt(actor.accountId);
    query.execute(LR"(SELECT RoleCode,ReaderID,IsEnabled,
        CONVERT(varchar(18),CONVERT(binary(8),AccountVersion),1)
        FROM dbo.Accounts WITH (HOLDLOCK,INDEX(PK_Accounts)) WHERE AccountID=?)");
    if (!query.next() || query.text(1) != (actor.role == Role::admin ? "ADMIN" : "READER") ||
        query.number(2) != actor.readerId || query.number(3) != 1 || query.text(4) != actor.accountVersion) {
        return Failure{ErrorCode::unauthenticated};
    }
    return Done{};
}

Result<AccountRecord> SqlAuthStore::findByLogin(const std::string& loginName) {
    return find(&loginName, 0);
}
Result<AccountRecord> SqlAuthStore::findById(Id accountId) { return find(nullptr, accountId); }

Result<AccountRecord> SqlAuthStore::find(const std::string* loginName, Id accountId) {
    try {
        odbc::Connection connection(config_);
        odbc::Statement query(connection);
        if (loginName) { query.bindText(*loginName, 64); }
        else { query.bindInt(accountId); }
        const auto sql = std::wstring(projection) + (loginName ? L"a.LoginName=?" : L"a.AccountID=?");
        query.execute(sql.c_str());
        if (!query.next()) { return Failure{ErrorCode::notFound}; }

        const auto id = query.number(1);
        const auto name = query.text(2);
        const auto role = query.text(3);
        const auto reader = query.number(4);
        const auto enabled = query.number(5);
        auto encoded = query.text(6);
        const auto version = query.text(7);
        if (!id || !name || !enabled || !version || version->size() != 18 ||
            (role != "ADMIN" && role != "READER") || (role == "ADMIN") == reader.has_value()) {
            return Failure{ErrorCode::internalError};
        }
        AccountRecord account{{*id, role == "ADMIN" ? Role::admin : Role::reader, reader},
                              *name, *version, *enabled == 1, std::nullopt};
        if (encoded) { account.passwordHash = PasswordHash{std::move(*encoded)}; }
        return account;
    } catch (const odbc::Failure& error) {
        return odbc::mapFailure(error);
    }
}

Result<bool> SqlAuthStore::enablePresetIfUnset(Id accountId, const PasswordHash& hash) {
    return enable(accountId, hash, Role::admin);
}
Result<bool> SqlAuthStore::enableSampleIfUnset(Id accountId, const PasswordHash& hash) {
    return enable(accountId, hash, Role::reader);
}

Result<bool> SqlAuthStore::enable(Id accountId, const PasswordHash& hash, Role expectedRole) {
    if (config_.name != L"LibrarySystem_Dev" && config_.name != L"LibrarySystem_Test_Integration" &&
        config_.name != L"LibrarySystem_Test_R5_Activation" &&
        config_.name != L"LibrarySystem_Test_Books" && config_.name != L"LibrarySystem_Test_Readers" &&
        config_.name != L"LibrarySystem_Test_Loans" && config_.name != L"LibrarySystem_Test_BusinessE2E") {
        return Failure{ErrorCode::forbidden};
    }
    try {
        odbc::Connection connection(config_);
        odbc::Transaction transaction(connection);
        {
            odbc::Statement command(connection);
            command.bindAscii(hash.encoded, 255);
            command.bindInt(accountId);
            const auto sql = std::wstring(activate) + (expectedRole == Role::admin ? adminOnly : samplesOnly);
            command.execute(sql.c_str());
            const auto count = command.affected();
            command.finish();
            if (count == 0) { return false; }
            if (count != 1) { return Failure{ErrorCode::internalError}; }
        }
        transaction.commit();
        return true;
    } catch (const odbc::CommitUnknown&) {
        return Failure{ErrorCode::commitUnknown};
    } catch (const odbc::Failure& error) {
        return odbc::mapFailure(error);
    }
}
}  // namespace library::auth
