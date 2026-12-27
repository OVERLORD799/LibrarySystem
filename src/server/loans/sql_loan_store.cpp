#include "loans/sql_loan_store.hpp"
#include "loans/loan_status.hpp"
#include "auth/sql_auth_store.hpp"
#include "infra/odbc.hpp"
#include "library/validation.hpp"

namespace library::loans {
namespace {
using odbc::Connection;
using odbc::Statement;
using Clock = SqlLoanStore::Clock;

template<class T, class Work>
Result<T> sqlResult(Work work, ErrorCode unique = ErrorCode::internalError) {
    try {
        return work();
    } catch (const odbc::CommitUnknown&) {
        return Failure{ErrorCode::commitUnknown};
    } catch (const odbc::Failure& error) {
        return odbc::mapFailure(error, unique);
    }
}

// 查询与写入回读共用同一投影。姓名、书名和当前类别来自关联表，借期与类别快照只读 Loans。
constexpr wchar_t projection[] = LR"(
    SELECT l.LoanID,l.ReaderID,c.BookID,l.CopyID,r.ReaderNumber,r.DisplayName,rc.CategoryName,
           b.Title,bc.CategoryName,l.LoanStatus,l.BorrowedAt,l.DueAt,l.ReaderCategorySnapshot,
           l.BorrowPeriodDaysSnapshot,l.ReturnedAt,l.CancelledAt,CONVERT(datetime2(3),SYSUTCDATETIME()))";
constexpr wchar_t joins[] = LR"(
    JOIN dbo.BookCopies AS c ON c.CopyID=l.CopyID
    JOIN dbo.Books AS b ON b.BookID=c.BookID
    JOIN dbo.BookCategories AS bc ON bc.BookCategoryID=b.BookCategoryID
    JOIN dbo.Readers AS r ON r.ReaderID=l.ReaderID
    JOIN dbo.ReaderCategories AS rc ON rc.ReaderCategoryID=r.ReaderCategoryID
)";
const std::wstring selectLoan = std::wstring(projection) + L" FROM dbo.Loans AS l " + joins;

Loan readLoan(Statement& query, const Clock& clock) {
    // ODBC SQLGetData 按列号递增读取，避免依赖函数实参的求值顺序。
    Loan loan{};
    loan.loanId = query.number(1).value();
    loan.readerId = query.number(2).value();
    loan.bookId = query.number(3).value();
    loan.copyId = query.number(4).value();
    loan.readerNumber = query.text(5).value();
    loan.displayName = query.text(6).value();
    loan.currentReaderCategoryName = query.text(7).value();
    loan.title = query.text(8).value();
    loan.bookCategoryName = query.text(9).value();
    loan.status = parseStatus(query.text(10).value()).value();
    loan.terms.borrowedAt = query.instant(11).value();
    loan.terms.dueAt = query.instant(12).value();
    loan.terms.readerCategorySnapshot = query.text(13).value();
    loan.terms.borrowPeriodDaysSnapshot = static_cast<std::int16_t>(query.number(14).value());
    loan.returnedAt = query.instant(15);
    loan.cancelledAt = query.instant(16);
    const auto now = clock ? clock() : query.instant(17).value();
    loan.isOverdue = loan.status == LoanStatus::borrowed && now > loan.terms.dueAt;
    return loan;
}

Result<Loan> oneLoan(Statement& query, const Clock& clock, ErrorCode missing) {
    if (!query.next()) {
        query.finish();
        return Failure{missing};
    }
    auto loan = readLoan(query, clock);
    const bool multiple = query.next();
    query.finish();
    if (multiple) { return Failure{ErrorCode::internalError}; }
    return loan;
}

Result<Loan> findLoan(const DatabaseConfig& config, const Clock& clock, std::optional<Id> readerId, Id loanId) {
    return sqlResult<Loan>([&] {
        Connection connection(config);
        Statement query(connection);
        query.bindInt(loanId);
        std::wstring sql = selectLoan + L" WHERE l.LoanID=?";
        if (readerId) {
            sql += L" AND l.ReaderID=?";
            query.bindInt(*readerId);
        }
        query.execute(sql.c_str());
        return oneLoan(query, clock, ErrorCode::notFound);
    });
}

Result<Page<Loan>> listLoans(const DatabaseConfig& config, const Clock& clock, const Filters& filters,
                             std::optional<Id> readerId, bool includeCancelled) {
    return sqlResult<Page<Loan>>([&] {
        Connection connection(config);
        Statement query(connection);
        // 只拼接固定谓词，所有筛选值均绑定。始终取首行的总数，超出末页仍返回准确 total。
        std::wstring sql = LR"(
            ;WITH ranked AS (
                SELECT l.LoanID,COUNT(*) OVER() AS Total,
                       ROW_NUMBER() OVER(ORDER BY l.LoanID DESC) AS Position
                FROM dbo.Loans AS l JOIN dbo.BookCopies AS c ON c.CopyID=l.CopyID WHERE 1=1)";
        if (readerId) {
            sql += L" AND l.ReaderID=?";
            query.bindInt(*readerId);
        }
        if (filters.bookId) {
            sql += L" AND c.BookID=?";
            query.bindInt(*filters.bookId);
        }
        if (filters.copyId) {
            sql += L" AND l.CopyID=?";
            query.bindInt(*filters.copyId);
        }
        if (filters.status) {
            sql += L" AND l.LoanStatus=?";
            query.bindAscii(statusName(*filters.status), 9);
        } else if (!includeCancelled) {
            sql += L" AND l.LoanStatus<>'CANCELLED'";
        }
        sql += L") ";
        sql += projection;
        sql += L",scope.Total FROM dbo.Loans AS l JOIN ranked AS scope ON scope.LoanID=l.LoanID ";
        sql += joins;
        sql += L" WHERE scope.Position=1 OR scope.Position BETWEEN ? AND ? ORDER BY scope.Position";
        const auto offset = pageOffset(filters.paging);
        query.bindBigInt(offset + 1);
        query.bindBigInt(offset + filters.paging.pageSize);
        query.execute(sql.c_str());

        Page<Loan> result{filters.paging, 0, {}};
        bool first = true;
        while (query.next()) {
            if (!first || offset == 0) { result.items.push_back(readLoan(query, clock)); }
            if (first) { result.total = query.number(18).value(); }
            first = false;
        }
        query.finish();
        return result;
    });
}

class SqlLoanTransaction final : public ILoanTransaction {
public:
    SqlLoanTransaction(const DatabaseConfig& config, const Principal& actor, Clock clock)
        : connection_(config), transaction_(connection_), actor_(actor), clock_(std::move(clock)) {}

    Result<ReaderRule> lockReaderRule(Id readerId) override {
        return sqlResult<ReaderRule>([&]() -> Result<ReaderRule> {
            if (!isReader(actor_) || actor_.readerId != readerId) { return Failure{ErrorCode::forbidden}; }
            ReaderRule rule{};
            Id categoryId{};
            {
                // 必须命中统一主键而非不同覆盖索引，保证同一人不同书目的最后一个名额互斥。
                Statement query(connection_);
                query.bindInt(readerId);
                query.execute(LR"(SELECT IsActive,ReaderCategoryID FROM dbo.Readers
                    WITH (UPDLOCK,HOLDLOCK,INDEX(PK_Readers)) WHERE ReaderID=?)");
                if (!query.next()) { return Failure{ErrorCode::unauthenticated}; }
                rule.isActive = query.number(1).value() == 1;
                categoryId = query.number(2).value();
            }
            const auto verified = auth::verifyWriter(connection_, actor_);
            if (const auto* error = std::get_if<Failure>(&verified)) { return *error; }
            Statement query(connection_);
            query.bindInt(categoryId);
            query.execute(LR"(SELECT CategoryName,MaxBorrowCount,BorrowPeriodDays
                FROM dbo.ReaderCategories WITH (HOLDLOCK,INDEX(PK_ReaderCategories))
                WHERE ReaderCategoryID=?)");
            if (!query.next()) { return Failure{ErrorCode::internalError}; }
            rule.currentReaderCategoryName = query.text(1).value();
            rule.maxBorrowCount = static_cast<std::int16_t>(query.number(2).value());
            rule.borrowPeriodDays = static_cast<std::int16_t>(query.number(3).value());
            return rule;
        });
    }

    Result<int> countBorrowed(Id readerId) override {
        return sqlResult<int>([&] {
            Statement query(connection_);
            query.bindInt(readerId);
            query.execute(L"SELECT COUNT(*) FROM dbo.Loans WHERE ReaderID=? AND LoanStatus='BORROWED'");
            if (!query.next()) { throw odbc::Failure{}; }
            return query.number(1).value();
        });
    }

    Result<Id> claimOneCopy(Id bookId) override {
        return sqlResult<Id>([&]() -> Result<Id> {
            {
                Statement exists(connection_);
                exists.bindInt(bookId);
                exists.execute(L"SELECT BookID FROM dbo.Books WITH (HOLDLOCK,INDEX(PK_Books)) WHERE BookID=?");
                if (!exists.next()) { return Failure{ErrorCode::notFound}; }
            }
            // 等待最后一册上的临时锁，不用 READPAST 跳过尚未提交的竞争者。
            Statement claim(connection_);
            claim.bindInt(bookId);
            claim.execute(LR"(SET NOCOUNT ON;
                DECLARE @chosen TABLE(CopyID int PRIMARY KEY);
                ;WITH candidate AS (
                    SELECT TOP (1) CopyID,IsBorrowed FROM dbo.BookCopies WITH (UPDLOCK,ROWLOCK)
                    WHERE BookID=? AND IsBorrowed=0 ORDER BY CopyID
                )
                UPDATE candidate SET IsBorrowed=1 OUTPUT inserted.CopyID INTO @chosen;
                SELECT CopyID FROM @chosen;)");
            if (!claim.next()) {
                claim.finish();
                return Failure{ErrorCode::noAvailableCopy};
            }
            const Id copyId = claim.number(1).value();
            const bool multiple = claim.next();
            claim.finish();
            if (multiple) { return Failure{ErrorCode::internalError}; }
            return copyId;
        });
    }

    Result<Instant> trustedUtcNow() override {
        return sqlResult<Instant>([&] {
            if (clock_) { return clock_(); }
            Statement query(connection_);
            query.execute(L"SELECT CONVERT(datetime2(3),SYSUTCDATETIME())");
            if (!query.next()) { throw odbc::Failure{}; }
            return query.instant(1).value();
        });
    }

    Result<Loan> insertLoan(Id readerId, Id copyId, const LoanTerms& terms) override {
        return sqlResult<Loan>([&] {
            Statement command(connection_);
            command.bindInt(readerId);
            command.bindInt(copyId);
            command.bindInstant(terms.borrowedAt);
            command.bindInstant(terms.dueAt);
            command.bindText(terms.readerCategorySnapshot, 60);
            command.bindInt(terms.borrowPeriodDaysSnapshot);
            // Loans 表有历史保护触发器。OUTPUT INTO 后核对实际落库记录与实体占用状态。
            const auto sql = LR"(SET NOCOUNT ON;
                DECLARE @written TABLE(LoanID int PRIMARY KEY);
                INSERT dbo.Loans(ReaderID,CopyID,BorrowedAt,DueAt,ReaderCategorySnapshot,BorrowPeriodDaysSnapshot)
                OUTPUT inserted.LoanID INTO @written VALUES (?,?,?,?,?,?);
                )" + selectLoan + L" JOIN @written AS w ON w.LoanID=l.LoanID WHERE c.IsBorrowed=1";
            command.execute(sql.c_str());
            return oneLoan(command, clock_, ErrorCode::internalError);
        }, ErrorCode::noAvailableCopy);
    }

    Result<Loan> lockOwnLoan(Id readerId, Id loanId) override {
        return sqlResult<Loan>([&] {
            Statement query(connection_);
            query.bindInt(loanId);
            query.bindInt(readerId);
            // 先拿排他锁再取时，防止从更新锁升级期间跨过撤销截止点。
            const auto sql = std::wstring(projection) +
                L" FROM dbo.Loans AS l WITH (XLOCK,ROWLOCK,HOLDLOCK,INDEX(PK_Loans)) " + joins +
                L" WHERE l.LoanID=? AND l.ReaderID=?";
            query.execute(sql.c_str());
            return oneLoan(query, clock_, ErrorCode::notFound);
        });
    }

    Result<Loan> closeIfBorrowed(Id readerId, Id loanId, CloseAction action, Instant now) override {
        return sqlResult<Loan>([&] {
            Statement command(connection_);
            command.bindInstant(now);
            command.bindInt(readerId);
            command.bindInt(loanId);
            std::wstring sql = LR"(SET NOCOUNT ON;
                DECLARE @now datetime2(3)=?;
                DECLARE @changed TABLE(LoanID int PRIMARY KEY);
                UPDATE dbo.Loans SET )";
            const bool cancel = action == CloseAction::cancel;
            sql += cancel ? L"LoanStatus='CANCELLED', CancelledAt=@now " : L"LoanStatus='RETURNED', ReturnedAt=@now ";
            sql += LR"(OUTPUT inserted.LoanID INTO @changed
                WHERE ReaderID=? AND LoanID=? AND LoanStatus='BORROWED' AND @now >= BorrowedAt)";
            if (cancel) { sql += L" AND DATEDIFF_BIG(millisecond,BorrowedAt,@now)<=600000"; }
            sql += L"; " + selectLoan + L" JOIN @changed AS x ON x.LoanID=l.LoanID";
            command.execute(sql.c_str());
            return oneLoan(command, clock_, ErrorCode::loanNotActive);
        });
    }

    Result<int> releaseIfOccupied(Id copyId) override {
        return sqlResult<int>([&] {
            Statement command(connection_);
            command.bindInt(copyId);
            command.execute(LR"(SET NOCOUNT ON;
                DECLARE @released TABLE(CopyID int PRIMARY KEY);
                UPDATE dbo.BookCopies SET IsBorrowed=0 OUTPUT inserted.CopyID INTO @released
                    WHERE CopyID=? AND IsBorrowed=1;
                SELECT COUNT(*) FROM @released AS r JOIN dbo.BookCopies AS c ON c.CopyID=r.CopyID
                    WHERE c.IsBorrowed=0;)");
            if (!command.next()) { throw odbc::Failure{}; }
            const int count = command.number(1).value();
            command.finish();
            return count;
        });
    }

    Result<Done> commit() override {
        return sqlResult<Done>([&] { transaction_.commit(); return Done{}; });
    }
    void rollback() noexcept override { transaction_.rollback(); }

private:
    Connection connection_;
    odbc::Transaction transaction_;
    Principal actor_;
    Clock clock_;
};
}  // namespace

Result<std::unique_ptr<ILoanTransaction>> SqlLoanStore::begin(const Principal& actor) {
    return sqlResult<std::unique_ptr<ILoanTransaction>>([&]() -> std::unique_ptr<ILoanTransaction> {
        return std::make_unique<SqlLoanTransaction>(config_, actor, clock_);
    });
}
Result<Page<Loan>> SqlLoanStore::listForReader(Id readerId, const MyQuery& query) {
    return listLoans(config_, clock_, query.filters, readerId, query.includeCancelled);
}
Result<Loan> SqlLoanStore::findForReader(Id readerId, Id loanId) {
    return findLoan(config_, clock_, readerId, loanId);
}
Result<Page<Loan>> SqlLoanStore::listForAdmin(const AdminQuery& query) {
    return listLoans(config_, clock_, query.filters, query.readerId, true);
}
Result<Loan> SqlLoanStore::findForAdmin(Id loanId) {
    return findLoan(config_, clock_, {}, loanId);
}
}  // namespace library::loans
