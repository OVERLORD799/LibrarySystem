#include "loans/contracts.hpp"
#include "loans/loan_status.hpp"
#include "library/validation.hpp"

namespace library::loans {
namespace {
bool validFilters(const Filters& filters) {
    return validPage(filters.paging) && filters.bookId.value_or(1) > 0 &&
           filters.copyId.value_or(1) > 0 && (!filters.status || statusName(*filters.status));
}

// 三种写操作先锁定同一读者，成功提交前不把业务结果交还调用方。
// 提交结果不明时不重试；具体事务对象负责断开尚未完成的连接。
template<class Operation>
Result<Loan> writeLoan(ILoanStore& store, const Principal& actor, Id targetId, Operation operation) {
    if (!isReader(actor)) { return Failure{ErrorCode::forbidden}; }
    if (targetId <= 0) { return Failure{ErrorCode::invalidArgument}; }
    auto started = store.begin(actor);
    if (const auto* error = std::get_if<Failure>(&started)) { return *error; }
    auto& transaction = std::get<std::unique_ptr<ILoanTransaction>>(started);
    if (!transaction) { return Failure{ErrorCode::internalError}; }
    const auto locked = transaction->lockReaderRule(*actor.readerId);
    if (const auto* error = std::get_if<Failure>(&locked)) {
        transaction->rollback();
        return *error;
    }
    auto result = operation(*transaction, *actor.readerId, std::get<ReaderRule>(locked));
    if (std::holds_alternative<Failure>(result)) {
        transaction->rollback();
        return result;
    }
    const auto committed = transaction->commit();
    if (const auto* error = std::get_if<Failure>(&committed)) {
        if (error->code != ErrorCode::commitUnknown) { transaction->rollback(); }
        return *error;
    }
    return result;
}

Result<Loan> closeLoan(ILoanStore& store, const Principal& actor, Id loanId, CloseAction action) {
    return writeLoan(store, actor, loanId,
        [=](ILoanTransaction& transaction, Id readerId, const ReaderRule&) -> Result<Loan> {
            // 暂停新借和下调额度均不影响已有记录的归还、撤销。
            const auto locked = transaction.lockOwnLoan(readerId, loanId);
            if (const auto* error = std::get_if<Failure>(&locked)) { return *error; }
            const auto& original = std::get<Loan>(locked);
            if (original.readerId != readerId || original.loanId != loanId) { return Failure{ErrorCode::notFound}; }
            if (original.status != LoanStatus::borrowed) { return Failure{ErrorCode::loanNotActive}; }

            // 等待读者锁、借阅锁之后才取时。条件写入再次使用这同一毫秒值。
            const auto clock = transaction.trustedUtcNow();
            if (const auto* error = std::get_if<Failure>(&clock)) { return *error; }
            const auto now = std::get<Instant>(clock);
            const auto borrowed = original.terms.borrowedAt;
            const bool cancel = action == CloseAction::cancel;
            if (cancel && (now < borrowed || now - borrowed > cancellationWindow)) {
                return Failure{ErrorCode::cancellationWindowExpired};
            }
            if (now < borrowed) { return Failure{ErrorCode::internalError}; }
            auto changed = transaction.closeIfBorrowed(readerId, loanId, action, now);
            if (const auto* error = std::get_if<Failure>(&changed)) { return *error; }
            const auto& closed = std::get<Loan>(changed);
            if (closed.loanId != loanId || closed.readerId != readerId || closed.copyId != original.copyId ||
                closed.status != (cancel ? LoanStatus::cancelled : LoanStatus::returned) ||
                (cancel ? closed.cancelledAt : closed.returnedAt) != now ||
                (cancel ? closed.returnedAt : closed.cancelledAt) || closed.isOverdue) {
                return Failure{ErrorCode::internalError};
            }
            const auto released = transaction.releaseIfOccupied(original.copyId);
            if (const auto* error = std::get_if<Failure>(&released)) { return *error; }
            if (std::get<int>(released) != 1) { return Failure{ErrorCode::internalError}; }
            return changed;
        });
}
}  // namespace

LoanService::LoanService(ILoanStore& store) : store_(store) {}

Result<Page<Loan>> LoanService::listMyLoans(const Principal& actor, const MyQuery& query) {
    if (!isReader(actor)) { return Failure{ErrorCode::forbidden}; }
    if (!validFilters(query.filters)) { return Failure{ErrorCode::invalidArgument}; }
    return store_.listForReader(*actor.readerId, query);
}

Result<Loan> LoanService::getMyLoan(const Principal& actor, Id loanId) {
    if (!isReader(actor)) { return Failure{ErrorCode::forbidden}; }
    if (loanId <= 0) { return Failure{ErrorCode::invalidArgument}; }
    return store_.findForReader(*actor.readerId, loanId);
}

Result<Loan> LoanService::borrowBook(const Principal& actor, Id bookId) {
    return writeLoan(store_, actor, bookId,
        [bookId](ILoanTransaction& transaction, Id readerId, const ReaderRule& rule) -> Result<Loan> {
            if (!rule.isActive) { return Failure{ErrorCode::readerInactive}; }
            if (rule.maxBorrowCount <= 0 || rule.borrowPeriodDays <= 0 ||
                !validText(rule.currentReaderCategoryName, 60)) { return Failure{ErrorCode::internalError}; }
            const auto count = transaction.countBorrowed(readerId);
            if (const auto* error = std::get_if<Failure>(&count)) { return *error; }
            if (std::get<int>(count) < 0) { return Failure{ErrorCode::internalError}; }
            if (std::get<int>(count) >= rule.maxBorrowCount) { return Failure{ErrorCode::borrowLimitReached}; }

            const auto copy = transaction.claimOneCopy(bookId);
            if (const auto* error = std::get_if<Failure>(&copy)) { return *error; }
            const auto copyId = std::get<Id>(copy);
            if (copyId <= 0) { return Failure{ErrorCode::internalError}; }
            const auto clock = transaction.trustedUtcNow();
            if (const auto* error = std::get_if<Failure>(&clock)) { return *error; }
            const auto now = std::get<Instant>(clock);
            const auto period = std::chrono::hours{24LL * rule.borrowPeriodDays};
            if (now > Instant::max() - period) { return Failure{ErrorCode::internalError}; }
            const LoanTerms terms{now, now + period, rule.currentReaderCategoryName, rule.borrowPeriodDays};
            auto inserted = transaction.insertLoan(readerId, copyId, terms);
            if (const auto* error = std::get_if<Failure>(&inserted)) { return *error; }
            const auto& loan = std::get<Loan>(inserted);
            if (loan.loanId <= 0 || loan.readerId != readerId || loan.bookId != bookId ||
                loan.copyId != copyId || loan.status != LoanStatus::borrowed || loan.returnedAt ||
                loan.cancelledAt || loan.terms.borrowedAt != now || loan.terms.dueAt != terms.dueAt ||
                loan.terms.readerCategorySnapshot != terms.readerCategorySnapshot ||
                loan.terms.borrowPeriodDaysSnapshot != terms.borrowPeriodDaysSnapshot) {
                return Failure{ErrorCode::internalError};
            }
            return inserted;
        });
}

Result<Loan> LoanService::returnLoan(const Principal& actor, Id loanId) {
    return closeLoan(store_, actor, loanId, CloseAction::returnBook);
}

Result<Loan> LoanService::cancelLoan(const Principal& actor, Id loanId) {
    return closeLoan(store_, actor, loanId, CloseAction::cancel);
}

Result<Page<Loan>> LoanService::listAllLoans(const Principal& actor, const AdminQuery& query) {
    if (!isAdmin(actor)) { return Failure{ErrorCode::forbidden}; }
    if (!validFilters(query.filters) || query.readerId.value_or(1) <= 0) {
        return Failure{ErrorCode::invalidArgument};
    }
    return store_.listForAdmin(query);
}

Result<Loan> LoanService::getAnyLoan(const Principal& actor, Id loanId) {
    if (!isAdmin(actor)) { return Failure{ErrorCode::forbidden}; }
    if (loanId <= 0) { return Failure{ErrorCode::invalidArgument}; }
    return store_.findForAdmin(loanId);
}
}  // namespace library::loans
