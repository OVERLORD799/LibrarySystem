#pragma once
#include "library/domain.hpp"
#include <memory>

namespace library::loans {
enum class LoanStatus { borrowed, returned, cancelled };
enum class CloseAction { returnBook, cancel };
struct Loan {
    Id loanId, readerId, bookId, copyId;
    std::string readerNumber, displayName, readerCategoryName, title, bookCategoryName;
    LoanStatus status;
    Instant borrowedAt;
    std::optional<Instant> returnedAt, cancelledAt;
};
struct Filters {
    PageRequest paging;
    std::optional<Id> bookId, copyId;
    std::optional<LoanStatus> status;
};
struct MyQuery { Filters filters; bool includeCancelled = false; };
struct AdminQuery { Filters filters; std::optional<Id> readerId; };

// 独占一个事务连接。未提交即离开作用域时，具体实现负责回滚并释放资源。
class ILoanTransaction {
public:
    virtual ~ILoanTransaction() = default;
    virtual Result<bool> readerIsActive(Id readerId) = 0;
    virtual Result<Id> claimOneCopy(Id bookId) = 0;
    virtual Result<Loan> insertLoan(Id readerId, Id copyId) = 0;
    virtual Result<Loan> lockOwnLoan(Id readerId, Id loanId) = 0;
    virtual Result<Loan> closeIfBorrowed(Id readerId, Id loanId, CloseAction action) = 0;
    virtual Result<int> releaseIfOccupied(Id copyId) = 0;
    virtual Result<Done> commit() = 0;
    virtual void rollback() noexcept = 0;
};

class ILoanStore {
public:
    virtual ~ILoanStore() = default;
    virtual Result<std::unique_ptr<ILoanTransaction>> begin() = 0;
    virtual Result<Page<Loan>> listForReader(Id readerId, const MyQuery&) = 0;
    virtual Result<Loan> findForReader(Id readerId, Id loanId) = 0;
    virtual Result<Page<Loan>> listForAdmin(const AdminQuery&) = 0;
    virtual Result<Loan> findForAdmin(Id loanId) = 0;
};

class LoanService {
public:
    explicit LoanService(ILoanStore& store);
    Result<Page<Loan>> listMyLoans(const Principal&, const MyQuery&);
    Result<Loan> getMyLoan(const Principal&, Id loanId);
    Result<Loan> borrowBook(const Principal&, Id bookId);
    Result<Loan> returnLoan(const Principal&, Id loanId);
    Result<Loan> cancelLoan(const Principal&, Id loanId);
    Result<Page<Loan>> listAllLoans(const Principal&, const AdminQuery&);
    Result<Loan> getAnyLoan(const Principal&, Id loanId);
private:
    ILoanStore& store_;
};
class LoanHandler;
class SqlLoanStore;
}  // namespace library::loans
