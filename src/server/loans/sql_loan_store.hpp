#pragma once
#include "loans/contracts.hpp"
#include "infra/config.hpp"
#include <functional>
#include <utility>

namespace library::loans {
class SqlLoanStore final : public ILoanStore {
public:
    // 正式服务使用数据库 UTC。独立测试进程可注入同一时钟验证毫秒边界。
    using Clock = std::function<Instant()>;
    explicit SqlLoanStore(const DatabaseConfig& config, Clock clock = {})
        : config_(config), clock_(std::move(clock)) {}
    Result<std::unique_ptr<ILoanTransaction>> begin(const Principal&) override;
    Result<Page<Loan>> listForReader(Id readerId, const MyQuery&) override;
    Result<Loan> findForReader(Id readerId, Id loanId) override;
    Result<Page<Loan>> listForAdmin(const AdminQuery&) override;
    Result<Loan> findForAdmin(Id loanId) override;
private:
    DatabaseConfig config_;
    Clock clock_;
};
}  // namespace library::loans
