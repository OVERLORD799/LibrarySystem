#include "readers/sql_reader_store.hpp"
#include "auth/sql_auth_store.hpp"
#include "infra/odbc.hpp"
#include "library/validation.hpp"
#include <utility>

namespace library::readers {
namespace {
using odbc::Connection;
using odbc::Statement;

template<class T, class Operation>
Result<T> withConnection(const DatabaseConfig& config, Operation execute) {
    try {
        Connection db(config);
        return execute(db);
    } catch (const Failure& fail) {
        return fail;
    } catch (const odbc::CommitUnknown&) {
        return Failure{ErrorCode::commitUnknown};
    } catch (const odbc::Failure& error) {
        return odbc::mapFailure(error);
    }
}

// 写入回调只在当前连接工作，全部语句完成且提交成功后才能把结果交给服务。
template<class T, class Operation>
Result<T> write(const DatabaseConfig& config, const Principal& actor, Operation execute) {
    return withConnection<T>(config, [&](Connection& db) {
        odbc::Transaction transaction(db);
        const auto verified = auth::verifyWriter(db, actor);
        if (const auto* error = std::get_if<Failure>(&verified)) { throw *error; }
        auto result = execute(db);
        transaction.commit();
        return result;
    });
}

template<class T>
T required(std::optional<T> value) {
    if (!value) { throw Failure{ErrorCode::internalError}; }
    return std::move(*value);
}

void changeOne(Statement& command, const wchar_t* sql, ErrorCode missing,
               ErrorCode duplicate = ErrorCode::internalError, ErrorCode reference = ErrorCode::internalError) {
    try {
        command.execute(sql);
        const auto count = command.affected();
        command.finish();
        if (count == 0) { throw Failure{missing}; }
        if (count != 1) { throw Failure{ErrorCode::internalError}; }
    } catch (const odbc::Failure& error) {
        throw odbc::mapFailure(error, duplicate, reference);
    }
}

Id insertAndGetId(Statement& command, const wchar_t* sql) {
    try {
        command.execute(sql);
        const auto id = command.next() ? command.number(1) : std::nullopt;
        const bool extra = id && command.next();
        command.finish();
        if (id.value_or(0) <= 0 || extra) { throw Failure{ErrorCode::internalError}; }
        return *id;
    } catch (const odbc::Failure& error) {
        throw odbc::mapFailure(error, ErrorCode::duplicate);
    }
}

ReaderCategory readCategory(Statement& row) {
    return {required(row.number(1)), {required(row.text(2)),
            static_cast<std::int16_t>(required(row.number(3))),
            static_cast<std::int16_t>(required(row.number(4)))}};
}

Reader readProfile(Statement& row) {
    return {required(row.number(1)),
            {required(row.text(2)), required(row.text(3)), required(row.number(4)), required(row.number(5)) == 1},
            required(row.text(6)), required(row.text(7))};
}

// 同一查询返回整组总数和目标页。保留第 1 行携带总数，即使目标页已越过末尾。
template<class T, class Decode>
Page<T> readPage(Statement& query, const std::wstring& sql, const PageRequest& paging,
                 SQLUSMALLINT totalColumn, Decode decode) {
    const auto offset = pageOffset(paging);
    query.bindBigInt(offset + 1);
    query.bindBigInt(offset + paging.pageSize);
    query.execute(sql.c_str());
    Page<T> result{paging, 0, {}};
    while (query.next()) {
        auto row = decode(query);
        const auto count = required(query.number(totalColumn));
        const bool headerOnly = offset > 0 && result.total == 0;
        result.total = count;
        if (!headerOnly) { result.items.push_back(std::move(row)); }
    }
    query.finish();
    return result;
}

void bindRules(Statement& command, const ReaderCategoryInput& input) {
    command.bindText(input.categoryName, 60);
    command.bindInt(input.maxBorrowCount);
    command.bindInt(input.borrowPeriodDays);
}

void bindProfile(Statement& command, const ReaderInput& input) {
    command.bindText(input.readerNumber, 32);
    command.bindText(input.displayName, 80);
    command.bindInt(input.readerCategoryId);
    command.bindInt(input.isActive ? 1 : 0);
}

void ensureCategory(Connection& db, Id categoryId) {
    Statement query(db);
    query.bindInt(categoryId);
    query.execute(L"SELECT ReaderCategoryID FROM dbo.ReaderCategories WITH (HOLDLOCK) WHERE ReaderCategoryID=?");
    if (!query.next()) { throw Failure{ErrorCode::notFound}; }
}

Reader getProfile(Connection& db, Id readerId, ErrorCode missing) {
    Statement query(db);
    query.bindInt(readerId);
    query.execute(LR"(
        SELECT r.ReaderID,r.ReaderNumber,r.DisplayName,r.ReaderCategoryID,r.IsActive,c.CategoryName,a.LoginName
        FROM dbo.Readers r JOIN dbo.ReaderCategories c ON c.ReaderCategoryID=r.ReaderCategoryID
        LEFT JOIN dbo.Accounts a ON a.ReaderID=r.ReaderID AND a.RoleCode='READER'
        WHERE r.ReaderID=?)");
    if (!query.next()) { throw Failure{missing}; }
    return readProfile(query);
}

struct Binding {
    Id accountId;
    std::string loginName;
    std::string version;
};

Binding lockReader(Connection& db, Id readerId) {
    // 与借阅写入锁定同一读者主键。分别查询保证先锁资料、再锁绑定账户。
    std::string number;
    {
        Statement query(db);
        query.bindInt(readerId);
        query.execute(L"SELECT ReaderNumber FROM dbo.Readers WITH (UPDLOCK,HOLDLOCK,INDEX(PK_Readers)) WHERE ReaderID=?");
        if (!query.next()) { throw Failure{ErrorCode::notFound}; }
        number = required(query.text(1));
    }
    Statement query(db);
    query.bindInt(readerId);
    query.execute(LR"(
        SELECT AccountID,LoginName,CONVERT(varchar(18),CONVERT(binary(8),AccountVersion),1)
        FROM dbo.Accounts WITH (UPDLOCK,HOLDLOCK) WHERE ReaderID=? AND RoleCode='READER')");
    if (!query.next()) { throw Failure{ErrorCode::internalError}; }
    Binding binding{required(query.number(1)), required(query.text(2)), required(query.text(3))};
    // 已有绑定异常只报告，不替旧数据猜测登录名。
    if (binding.loginName != number || binding.version.size() != 18) { throw Failure{ErrorCode::internalError}; }
    return binding;
}
}  // namespace

Result<Page<ReaderCategory>> SqlReaderStore::categories(const ListQuery& filter) {
    return withConnection<Page<ReaderCategory>>(config_, [&](Connection& db) {
        Statement query(db);
        std::wstring sql = LR"(
            WITH Ordered AS (
                SELECT ReaderCategoryID,CategoryName,MaxBorrowCount,BorrowPeriodDays,
                       ROW_NUMBER() OVER(ORDER BY ReaderCategoryID) AS Position, COUNT(*) OVER() AS Total
                FROM dbo.ReaderCategories )";
        if (filter.keyword) {
            sql += L"WHERE CHARINDEX(?,CategoryName)>0";
            query.bindText(*filter.keyword, 200);
        }
        sql += LR"()
            SELECT ReaderCategoryID,CategoryName,MaxBorrowCount,BorrowPeriodDays,Total
            FROM Ordered WHERE Position=1 OR Position BETWEEN ? AND ? ORDER BY Position)";
        return readPage<ReaderCategory>(query, sql, filter.paging, 5, readCategory);
    });
}

Result<ReaderCategory> SqlReaderStore::category(Id categoryId) {
    return withConnection<ReaderCategory>(config_, [&](Connection& db) {
        Statement query(db);
        query.bindInt(categoryId);
        query.execute(LR"(SELECT ReaderCategoryID,CategoryName,MaxBorrowCount,BorrowPeriodDays
            FROM dbo.ReaderCategories WHERE ReaderCategoryID=?)");
        if (!query.next()) { throw Failure{ErrorCode::notFound}; }
        return readCategory(query);
    });
}

Result<ReaderCategory> SqlReaderStore::insertCategory(const Principal& actor, const ReaderCategoryInput& input) {
    return write<ReaderCategory>(config_, actor, [&](Connection& db) {
        Statement insert(db);
        bindRules(insert, input);
        const auto id = insertAndGetId(insert, LR"(
            SET NOCOUNT ON;
            DECLARE @created TABLE (id int);
            INSERT INTO dbo.ReaderCategories(CategoryName,MaxBorrowCount,BorrowPeriodDays)
                OUTPUT inserted.ReaderCategoryID INTO @created VALUES(?,?,?);
            SET NOCOUNT OFF;
            SELECT id FROM @created;)");
        return ReaderCategory{id, input};
    });
}

Result<ReaderCategory> SqlReaderStore::updateCategory(const Principal& actor, Id categoryId,
                                                      const ReaderCategoryInput& input) {
    return write<ReaderCategory>(config_, actor, [&](Connection& db) {
        Statement command(db);
        bindRules(command, input);
        command.bindInt(categoryId);
        changeOne(command, LR"(UPDATE dbo.ReaderCategories SET CategoryName=?,MaxBorrowCount=?,BorrowPeriodDays=?
            WHERE ReaderCategoryID=?)", ErrorCode::notFound, ErrorCode::duplicate);
        return ReaderCategory{categoryId, input};
    });
}

Result<Done> SqlReaderStore::deleteCategory(const Principal& actor, Id categoryId) {
    return write<Done>(config_, actor, [&](Connection& db) {
        {
            Statement check(db);
            check.bindInt(categoryId);
            check.execute(L"SELECT TOP(1) 1 FROM dbo.Readers WHERE ReaderCategoryID=?");
            if (check.next()) { throw Failure{ErrorCode::inUse}; }
        }
        Statement remove(db);
        remove.bindInt(categoryId);
        changeOne(remove, L"DELETE FROM dbo.ReaderCategories WHERE ReaderCategoryID=?",
                  ErrorCode::notFound, ErrorCode::internalError, ErrorCode::inUse);
        return Done{};
    });
}

Result<Page<Reader>> SqlReaderStore::readers(const ReaderQuery& filter) {
    return withConnection<Page<Reader>>(config_, [&](Connection& db) {
        Statement query(db);
        std::wstring sql = LR"(
            WITH Ordered AS (
                SELECT r.ReaderID,r.ReaderNumber,r.DisplayName,r.ReaderCategoryID,r.IsActive,c.CategoryName,a.LoginName,
                       ROW_NUMBER() OVER(ORDER BY r.ReaderID) AS Position, COUNT(*) OVER() AS Total
                FROM dbo.Readers r JOIN dbo.ReaderCategories c ON c.ReaderCategoryID=r.ReaderCategoryID
                LEFT JOIN dbo.Accounts a ON a.ReaderID=r.ReaderID AND a.RoleCode='READER'
                WHERE 1=1 )";
        if (filter.list.keyword) {
            sql += L" AND (CHARINDEX(?,r.ReaderNumber)>0 OR CHARINDEX(?,r.DisplayName)>0)";
            query.bindText(*filter.list.keyword, 200);
            query.bindText(*filter.list.keyword, 200);
        }
        if (filter.readerCategoryId) {
            sql += L" AND r.ReaderCategoryID=?";
            query.bindInt(*filter.readerCategoryId);
        }
        if (filter.isActive) {
            sql += L" AND r.IsActive=?";
            query.bindInt(*filter.isActive ? 1 : 0);
        }
        sql += LR"()
            SELECT ReaderID,ReaderNumber,DisplayName,ReaderCategoryID,IsActive,CategoryName,LoginName,Total
            FROM Ordered WHERE Position=1 OR Position BETWEEN ? AND ? ORDER BY Position)";
        return readPage<Reader>(query, sql, filter.list.paging, 8, readProfile);
    });
}

Result<Reader> SqlReaderStore::reader(Id readerId) {
    return withConnection<Reader>(config_, [&](Connection& db) { return getProfile(db, readerId, ErrorCode::notFound); });
}

Result<Done> SqlReaderStore::checkCreation(const ReaderInput& input) {
    return withConnection<Done>(config_, [&](Connection& db) {
        Statement query(db);
        query.bindInt(input.readerCategoryId);
        query.bindText(input.readerNumber, 32);
        query.bindText(input.readerNumber, 64);
        query.execute(LR"(SELECT CASE
            WHEN NOT EXISTS (SELECT 1 FROM dbo.ReaderCategories WHERE ReaderCategoryID=?) THEN 1
            WHEN EXISTS (SELECT 1 FROM dbo.Readers WHERE ReaderNumber=?) THEN 2
            WHEN EXISTS (SELECT 1 FROM dbo.Accounts WHERE LoginName=?) THEN 3 ELSE 0 END)");
        if (!query.next()) { throw Failure{ErrorCode::internalError}; }
        switch (required(query.number(1))) {
        case 0: return Done{};
        case 1: throw Failure{ErrorCode::notFound};
        case 2: throw Failure{ErrorCode::duplicate};
        case 3: throw Failure{ErrorCode::duplicateLoginName};
        default: throw Failure{ErrorCode::internalError};
        }
    });
}

Result<Reader> SqlReaderStore::insertReaderWithAccount(const Principal& actor, const ReaderInput& input,
                                                       const auth::PasswordHash& hash) {
    return write<Reader>(config_, actor, [&](Connection& db) {
        ensureCategory(db, input.readerCategoryId);
        Id id;
        {
            Statement insert(db);
            bindProfile(insert, input);
            id = insertAndGetId(insert, LR"(
                SET NOCOUNT ON;
                DECLARE @created TABLE (id int);
                INSERT INTO dbo.Readers(ReaderNumber,DisplayName,ReaderCategoryID,IsActive)
                    OUTPUT inserted.ReaderID INTO @created VALUES(?,?,?,?);
                SET NOCOUNT OFF;
                SELECT id FROM @created;)");
        }
        {
            Statement account(db);
            account.bindText(input.readerNumber, 64);
            account.bindInt(id);
            account.bindAscii(hash.encoded, 255);
            changeOne(account, LR"(INSERT INTO dbo.Accounts(LoginName,RoleCode,ReaderID,PasswordHash,IsEnabled)
                VALUES(?,'READER',?,?,1))", ErrorCode::internalError, ErrorCode::duplicateLoginName);
        }
        auto profile = getProfile(db, id, ErrorCode::internalError);
        if (profile.loginName != input.readerNumber || profile.reader.readerNumber != input.readerNumber) {
            throw Failure{ErrorCode::internalError};
        }
        return profile;
    });
}

Result<ReaderUpdate> SqlReaderStore::updateReader(const Principal& actor, Id readerId, const ReaderInput& input) {
    return write<ReaderUpdate>(config_, actor, [&](Connection& db) {
        const auto binding = lockReader(db, readerId);
        ensureCategory(db, input.readerCategoryId);
        {
            Statement update(db);
            bindProfile(update, input);
            update.bindInt(readerId);
            changeOne(update, LR"(UPDATE dbo.Readers SET ReaderNumber=?,DisplayName=?,ReaderCategoryID=?,IsActive=?
                WHERE ReaderID=?)", ErrorCode::internalError, ErrorCode::duplicate);
        }
        const bool renamed = binding.loginName != input.readerNumber;
        if (renamed) {
            Statement account(db);
            account.bindText(input.readerNumber, 64);
            account.bindInt(binding.accountId);
            account.bindInt(readerId);
            changeOne(account, LR"(UPDATE dbo.Accounts SET LoginName=?
                WHERE AccountID=? AND ReaderID=? AND RoleCode='READER')",
                ErrorCode::internalError, ErrorCode::duplicateLoginName);
        }
        auto profile = getProfile(db, readerId, ErrorCode::internalError);
        if (profile.loginName != input.readerNumber || profile.reader.readerNumber != input.readerNumber) {
            throw Failure{ErrorCode::internalError};
        }
        ReaderUpdate result{std::move(profile), std::nullopt};
        if (renamed) {
            result.invalidateAccountId = binding.accountId;
            result.previousVersion = binding.version;
        }
        return result;
    });
}

Result<Id> SqlReaderStore::deleteReaderWithAccount(const Principal& actor, Id readerId) {
    return write<Id>(config_, actor, [&](Connection& db) {
        const auto binding = lockReader(db, readerId);
        {
            Statement history(db);
            history.bindInt(readerId);
            history.execute(L"SELECT TOP(1) 1 FROM dbo.Loans WHERE ReaderID=?");
            if (history.next()) { throw Failure{ErrorCode::inUse}; }
        }
        {
            Statement account(db);
            account.bindInt(binding.accountId);
            account.bindInt(readerId);
            changeOne(account, L"DELETE FROM dbo.Accounts WHERE AccountID=? AND ReaderID=? AND RoleCode='READER'",
                      ErrorCode::internalError);
        }
        Statement remove(db);
        remove.bindInt(readerId);
        changeOne(remove, L"DELETE FROM dbo.Readers WHERE ReaderID=?",
                  ErrorCode::internalError, ErrorCode::internalError, ErrorCode::inUse);
        return binding.accountId;
    });
}
}  // namespace library::readers
