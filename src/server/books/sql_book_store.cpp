#include "books/sql_book_store.hpp"
#include "auth/sql_auth_store.hpp"
#include "infra/odbc.hpp"
#include "library/validation.hpp"
#include <set>
#include <utility>

namespace library::books {
namespace {
using odbc::Connection;
using odbc::Statement;

// 不复用连接，也不在 Store 中缓存含用户数据的语句。写事务在成功后才交出结果。
template<class T, class Work>
Result<T> read(const DatabaseConfig& config, Work work) {
    try {
        Connection db(config);
        return work(db);
    } catch (const odbc::Failure& error) {
        return odbc::mapFailure(error);
    }
}

template<class T, class Work>
Result<T> write(const DatabaseConfig& config, const Principal& actor, Work work,
                ErrorCode unique = ErrorCode::internalError, ErrorCode reference = ErrorCode::internalError) {
    try {
        Connection db(config);
        odbc::Transaction transaction(db);
        const auto verified = auth::verifyWriter(db, actor);
        if (const auto* error = std::get_if<Failure>(&verified)) { return *error; }
        Result<T> result = work(db);
        if (std::holds_alternative<T>(result)) { transaction.commit(); }
        return result;
    } catch (const odbc::CommitUnknown&) {
        return Failure{ErrorCode::commitUnknown};
    } catch (const odbc::Failure& error) {
        return odbc::mapFailure(error, unique, reference);
    }
}

constexpr wchar_t bookProjection[] = LR"(
    b.BookID,b.BookCategoryID,b.Title,b.Author,b.Publisher,b.ISBN,c.CategoryName,
    i.TotalCopies,i.AvailableCopies
    FROM dbo.Books b
    JOIN dbo.BookCategories c ON c.BookCategoryID=b.BookCategoryID
    JOIN dbo.BookInventory i ON i.BookID=b.BookID)";
constexpr wchar_t copyProjection[] = L"CopyID,BookID,ShelfLocation,IsBorrowed FROM dbo.BookCopies";
constexpr wchar_t categoryProjection[] = L"BookCategoryID,CategoryName FROM dbo.BookCategories";

Category readCategory(Statement& row, SQLUSMALLINT column) {
    return {row.number(column++).value(), row.text(column++).value()};
}
Book readBook(Statement& row, SQLUSMALLINT column) {
    return {row.number(column++).value(),
            {row.number(column++).value(), row.text(column++).value(), row.text(column++).value(), row.text(column++), row.text(column++)},
            row.text(column++).value(), row.number(column++).value(), row.number(column++).value()};
}
Copy readCopy(Statement& row, SQLUSMALLINT column) {
    return {row.number(column++).value(), row.number(column++).value(), row.text(column++).value(), row.number(column++).value() == 1};
}

template<class T>
Result<T> findOne(Connection& db, Id id, const wchar_t* projection, const wchar_t* key, T (*decode)(Statement&, SQLUSMALLINT)) {
    Statement row(db);
    row.bindInt(id);
    const auto sql = std::wstring(L"SELECT ") + projection + L" WHERE " + key + L"=?";
    row.execute(sql.c_str());
    if (!row.next()) { return Failure{ErrorCode::notFound}; }
    auto result = decode(row, 1);
    row.finish();
    return result;
}

// 仅拼接内部 SQL 片段。总数与页数据取自同一查询。越界时返回第一行作为总数载体，不返回该项。
template<class T>
Page<T> fetchPage(Statement& query, const PageRequest& paging, const std::wstring& projection,
                  const wchar_t* key, T (*decode)(Statement&, SQLUSMALLINT)) {
    const auto start = pageOffset(paging);
    query.bindBigInt(start + 1);
    query.bindBigInt(start + paging.pageSize);
    query.bindBigInt(start);
    const auto sql = std::wstring(L"WITH numbered AS (SELECT COUNT(*) OVER() AS totalRows, ROW_NUMBER() OVER(ORDER BY ")
        + key + L") AS rn, " + projection + LR"()
        SELECT * FROM numbered WHERE rn BETWEEN ? AND ? OR (rn=1 AND totalRows<=?) ORDER BY rn)";
    query.execute(sql.c_str());
    Page<T> result{paging, 0, {}};
    while (query.next()) {
        result.total = query.number(1).value();
        if (result.total <= start) { continue; }
        result.items.push_back(decode(query, 3));
    }
    return result;
}

Result<Done> removeOne(Connection& db, Id id, const wchar_t* sql) {
    Statement command(db);
    command.bindInt(id);
    command.execute(sql);
    const auto changed = command.affected();
    command.finish();
    if (!changed) { return Failure{ErrorCode::notFound}; }
    if (changed != 1) { return Failure{ErrorCode::internalError}; }
    return Done{};
}

Id insertedId(Statement& command, const wchar_t* sql) {
    command.execute(sql);
    if (!command.next()) { throw odbc::Failure{}; }
    const auto id = command.number(1);
    if (!id || command.next()) { throw odbc::Failure{}; }
    command.finish();
    return *id;
}

void bindBook(Statement& command, const BookInput& input) {
    command.bindInt(input.bookCategoryId);
    command.bindText(input.title, 200);
    command.bindText(input.author, 120);
    command.bindOptionalText(input.publisher, 120);
    command.bindOptionalAscii(input.isbn, 13);
}

bool bookExists(Connection& db, Id id, bool lock) {
    Statement query(db);
    query.bindInt(id);
    query.execute(lock ? L"SELECT BookID FROM dbo.Books WITH (UPDLOCK,HOLDLOCK,INDEX(PK_Books)) WHERE BookID=?"
                       : L"SELECT BookID FROM dbo.Books WHERE BookID=?");
    return query.next();
}

bool categoryExists(Connection& db, Id id) {
    Statement query(db);
    query.bindInt(id);
    query.execute(L"SELECT BookCategoryID FROM dbo.BookCategories WITH (HOLDLOCK) WHERE BookCategoryID=?");
    return query.next();
}

// 一条输入记录一次参数化写入。先收集本次新增的标识，再回查实际状态，避免假定 ID 连续。
// 数字表恰能展开 1000 册。内层 OUTPUT INTO 允许 SQL Server 触发器，末尾仍检查全部结果。
void insertCopies(Connection& db, const CopyBatchItem& row, std::vector<Copy>& output) {
    Statement command(db);
    command.bindInt(row.quantity);
    command.bindInt(row.bookId);
    command.bindText(row.shelfLocation, 80);
    command.execute(LR"(
        SET NOCOUNT ON;
        DECLARE @added TABLE(CopyID int PRIMARY KEY);
        WITH digits(n) AS (SELECT * FROM (VALUES(0),(1),(2),(3),(4),(5),(6),(7),(8),(9)) n(d))
        INSERT dbo.BookCopies (BookID,ShelfLocation)
        OUTPUT INSERTED.CopyID INTO @added
        SELECT TOP (CAST(? AS int)) CAST(? AS int), CAST(? AS nvarchar(80))
        FROM digits a CROSS JOIN digits b CROSS JOIN digits c;
        SELECT c.CopyID,c.BookID,c.ShelfLocation,c.IsBorrowed
        FROM @added a JOIN dbo.BookCopies c ON c.CopyID=a.CopyID ORDER BY c.CopyID;)");
    int created = 0;
    while (command.next()) {
        auto copy = readCopy(command, 1);
        if (copy.bookId != row.bookId || copy.isBorrowed || copy.shelfLocation != row.shelfLocation) {
            throw odbc::Failure{};
        }
        output.emplace_back(std::move(copy));
        ++created;
    }
    command.finish();
    if (created != row.quantity) { throw odbc::Failure{}; }
}

Result<BatchOutcome> process(Connection& db, const CopyBatchRequest& request) {
    std::set<Id> ids, missing;
    int total = 0;
    for (const auto& item : request.items) {
        ids.insert(item.bookId);
        total += item.quantity;
    }
    // 按 BookID 去重升序锁定，按来源顺序定位错误和新增副本。预览不持有登记锁。
    for (const auto id : ids) {
        if (!bookExists(db, id, !request.previewOnly)) { missing.insert(id); }
    }
    if (!missing.empty()) {
        Failure error{ErrorCode::invalidBatch};
        int record = 0;
        for (const auto& item : request.items) {
            ++record;
            if (missing.count(item.bookId)) {
                error.issues.push_back({record, item.sourceLine, "bookId", "书目不存在，请核对编号。"});
            }
        }
        return error;
    }
    if (request.previewOnly) { return BatchOutcome{BatchPreview{static_cast<int>(request.items.size()), total}}; }
    std::vector<Copy> copies;
    copies.reserve(total);
    int record = 0;
    for (const auto& item : request.items) {
        ++record;
        try {
            insertCopies(db, item, copies);
        } catch (const odbc::Failure& error) {
            // 书目已按主键加锁，547 表示该行违反副本约束。连接故障、死锁等保持统一错误。
            if (error.kind() != odbc::Kind::reference) { throw; }
            return Failure{ErrorCode::invalidBatch, {{record, item.sourceLine, "shelfLocation",
                                                      "存放位置不符合馆藏约束，整批未录入。"}}};
        }
    }
    return BatchOutcome{std::move(copies)};
}
}  // namespace

Result<Page<Category>> SqlBookStore::categories(const ListQuery& input) {
    return read<Page<Category>>(config_, [&](Connection& db) {
        Statement query(db);
        std::wstring sql = categoryProjection;
        if (input.keyword) {
            query.bindText(*input.keyword, 200);
            sql += L" WHERE CHARINDEX(?,CategoryName)>0";
        }
        return fetchPage(query, input.paging, sql, L"BookCategoryID", readCategory);
    });
}

Result<Category> SqlBookStore::category(Id id) {
    return read<Category>(config_, [id](Connection& db) {
        return findOne(db, id, categoryProjection, L"BookCategoryID", readCategory);
    });
}

Result<Category> SqlBookStore::insertCategory(const Principal& actor, const std::string& name) {
    return write<Category>(config_, actor, [&](Connection& db) {
        Statement command(db);
        command.bindText(name, 60);
        const auto id = insertedId(command, LR"(
            SET NOCOUNT ON;
            INSERT dbo.BookCategories(CategoryName) VALUES(?);
            SELECT CAST(SCOPE_IDENTITY() AS int);)");
        return Category{id, name};
    }, ErrorCode::duplicate);
}

Result<Category> SqlBookStore::renameCategory(const Principal& actor, Id id, const std::string& name) {
    return write<Category>(config_, actor, [&](Connection& db) -> Result<Category> {
        Statement command(db);
        command.bindText(name, 60);
        command.bindInt(id);
        command.execute(L"UPDATE dbo.BookCategories SET CategoryName=? WHERE BookCategoryID=?");
        const auto changed = command.affected();
        command.finish();
        if (!changed) { return Failure{ErrorCode::notFound}; }
        if (changed != 1) { return Failure{ErrorCode::internalError}; }
        return Category{id, name};
    }, ErrorCode::duplicate);
}

Result<Done> SqlBookStore::deleteCategory(const Principal& actor, Id id) {
    return write<Done>(config_, actor, [id](Connection& db) {
        return removeOne(db, id, L"DELETE dbo.BookCategories WHERE BookCategoryID=?");
    }, ErrorCode::internalError, ErrorCode::inUse);
}

Result<Page<Book>> SqlBookStore::books(const BookQuery& input) {
    return read<Page<Book>>(config_, [&](Connection& db) {
        Statement query(db);
        std::wstring sql = std::wstring(bookProjection) + L" WHERE 1=1";
        if (input.list.keyword) {
            for (int i = 0; i < 3; ++i) { query.bindText(*input.list.keyword, 200); }
            sql += L" AND (CHARINDEX(?,b.Title)>0 OR CHARINDEX(?,b.Author)>0 OR CHARINDEX(?,b.ISBN)>0)";
        }
        if (input.bookCategoryId) {
            query.bindInt(*input.bookCategoryId);
            sql += L" AND b.BookCategoryID=?";
        }
        if (input.availableOnly) { sql += L" AND i.AvailableCopies>0"; }
        return fetchPage(query, input.list.paging, sql, L"b.BookID", readBook);
    });
}

Result<Book> SqlBookStore::book(Id id) {
    return read<Book>(config_, [id](Connection& db) {
        return findOne(db, id, bookProjection, L"b.BookID", readBook);
    });
}

Result<Book> SqlBookStore::insertBookWithCopies(const Principal& actor, const NewBook& request) {
    return write<Book>(config_, actor, [&](Connection& db) -> Result<Book> {
        if (!categoryExists(db, request.book.bookCategoryId)) { return Failure{ErrorCode::notFound}; }
        Statement command(db);
        bindBook(command, request.book);
        const auto id = insertedId(command, LR"(
            SET NOCOUNT ON;
            INSERT dbo.Books(BookCategoryID,Title,Author,Publisher,ISBN) VALUES(?,?,?,?,?);
            SELECT CAST(SCOPE_IDENTITY() AS int);)");
        if (request.initialCopies) {
            std::vector<Copy> created;
            const auto& batch = *request.initialCopies;
            insertCopies(db, {id, batch.quantity, batch.shelfLocation, 1}, created);
        }
        return findOne(db, id, bookProjection, L"b.BookID", readBook);
    }, ErrorCode::duplicate);
}

Result<Book> SqlBookStore::updateBook(const Principal& actor, Id id, const BookInput& input) {
    return write<Book>(config_, actor, [&](Connection& db) -> Result<Book> {
        if (!categoryExists(db, input.bookCategoryId)) { return Failure{ErrorCode::notFound}; }
        Statement command(db);
        bindBook(command, input);
        command.bindInt(id);
        command.execute(L"UPDATE dbo.Books SET BookCategoryID=?,Title=?,Author=?,Publisher=?,ISBN=? WHERE BookID=?");
        const auto changed = command.affected();
        command.finish();
        if (!changed) { return Failure{ErrorCode::notFound}; }
        if (changed != 1) { return Failure{ErrorCode::internalError}; }
        return findOne(db, id, bookProjection, L"b.BookID", readBook);
    }, ErrorCode::duplicate);
}

Result<Done> SqlBookStore::deleteBook(const Principal& actor, Id id) {
    return write<Done>(config_, actor, [id](Connection& db) {
        return removeOne(db, id, L"DELETE dbo.Books WHERE BookID=?");
    }, ErrorCode::internalError, ErrorCode::inUse);
}

Result<Page<Copy>> SqlBookStore::copies(const CopyQuery& input) {
    return read<Page<Copy>>(config_, [&](Connection& db) -> Result<Page<Copy>> {
        if (!bookExists(db, input.bookId, false)) { return Failure{ErrorCode::notFound}; }
        Statement query(db);
        query.bindInt(input.bookId);
        std::wstring sql = std::wstring(copyProjection) + L" WHERE BookID=?";
        if (input.isBorrowed) {
            query.bindInt(*input.isBorrowed ? 1 : 0);
            sql += L" AND IsBorrowed=?";
        }
        return fetchPage(query, input.paging, sql, L"CopyID", readCopy);
    });
}

Result<Copy> SqlBookStore::copy(Id id) {
    return read<Copy>(config_, [id](Connection& db) {
        return findOne(db, id, copyProjection, L"CopyID", readCopy);
    });
}

Result<BatchOutcome> SqlBookStore::processBatch(const Principal& actor, const CopyBatchRequest& request) {
    const auto work = [&](Connection& db) { return process(db, request); };
    if (request.previewOnly) { return read<BatchOutcome>(config_, work); }
    return write<BatchOutcome>(config_, actor, work);
}

Result<Copy> SqlBookStore::moveCopy(const Principal& actor, Id id, const std::string& location) {
    return write<Copy>(config_, actor, [&](Connection& db) -> Result<Copy> {
        Statement command(db);
        command.bindText(location, 80);
        command.bindInt(id);
        command.execute(L"UPDATE dbo.BookCopies SET ShelfLocation=? WHERE CopyID=?");
        const auto changed = command.affected();
        command.finish();
        if (!changed) { return Failure{ErrorCode::notFound}; }
        if (changed != 1) { return Failure{ErrorCode::internalError}; }
        return findOne(db, id, copyProjection, L"CopyID", readCopy);
    });
}

Result<Done> SqlBookStore::deleteUnusedCopy(const Principal& actor, Id id) {
    return write<Done>(config_, actor, [id](Connection& db) -> Result<Done> {
        {
            Statement query(db);
            query.bindInt(id);
            query.execute(L"SELECT IsBorrowed FROM dbo.BookCopies WITH (UPDLOCK,HOLDLOCK) WHERE CopyID=?");
            if (!query.next()) { return Failure{ErrorCode::notFound}; }
            if (query.number(1) != 0) { return Failure{ErrorCode::inUse}; }
        }
        // FK_Loans_Copy 将任何历史（包括已还和已撤销）统一映射为占用冲突。
        return removeOne(db, id, L"DELETE dbo.BookCopies WHERE CopyID=? AND IsBorrowed=0");
    }, ErrorCode::internalError, ErrorCode::inUse);
}
}  // namespace library::books
