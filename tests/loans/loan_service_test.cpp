#include "loans/contracts.hpp"
#include <iostream>
#include <limits>
#include <stdexcept>
#include <string_view>

using namespace library;
using namespace library::loans;
using namespace std::chrono_literals;
namespace {
const Principal reader{20, Role::reader, 12, "v7"};
const Principal admin{1, Role::admin, {}};
const Instant start{1700000000123ms};

void require(bool condition, const char* reason) {
    if (!condition) { throw std::runtime_error(reason); }
}
template<class T>
void rejects(const Result<T>& value, ErrorCode code) {
    const auto* error = std::get_if<Failure>(&value);
    require(error && error->code == code, "unexpected result or failure code");
}

struct State {
    ReaderRule rule{true, "研究生", 2, 7};
    Loan loan{101, 12, 22, 33, "00012", "测试甲", "研究生", "借阅样书", "技术",
              LoanStatus::borrowed, {start, start + 168h, "研究生", 7}, false, {}, {}};
    int count = 1, released = 1;
    Instant now = start;
    std::string steps, failAt;
    ErrorCode failure = ErrorCode::databaseUnavailable;
    bool inconsistentCopy = false;

    bool step(const std::string& action) {
        steps.append(action).append(" ");
        return failAt == action;
    }
};

class TestTransaction final : public ILoanTransaction {
public:
    explicit TestTransaction(State& state) : state_(state) {}
    Result<ReaderRule> lockReaderRule(Id readerId) override {
        require(readerId == *reader.readerId, "wrong reader lock");
        if (state_.step("lock")) { return Failure{state_.failure}; }
        return state_.rule;
    }
    Result<int> countBorrowed(Id readerId) override {
        require(readerId == *reader.readerId, "wrong reader count");
        if (state_.step("count")) { return Failure{state_.failure}; }
        return state_.count;
    }
    Result<Instant> trustedUtcNow() override {
        if (state_.step("utc")) { return Failure{state_.failure}; }
        return state_.now;
    }
    Result<Id> claimOneCopy(Id bookId) override {
        require(bookId == state_.loan.bookId, "wrong book");
        if (state_.step("claim")) { return Failure{state_.failure}; }
        return state_.loan.copyId;
    }
    Result<Loan> insertLoan(Id readerId, Id copyId, const LoanTerms& terms) override {
        require(readerId == *reader.readerId && copyId == state_.loan.copyId, "wrong loan identities");
        if (state_.step("insert")) { return Failure{state_.failure}; }
        auto result = state_.loan;
        result.terms = terms;
        if (state_.inconsistentCopy) { ++result.copyId; }
        return result;
    }
    Result<Loan> lockOwnLoan(Id readerId, Id loanId) override {
        require(readerId == *reader.readerId && loanId == state_.loan.loanId, "wrong owner lock");
        if (state_.step("own")) { return Failure{state_.failure}; }
        return state_.loan;
    }
    Result<Loan> closeIfBorrowed(Id readerId, Id loanId, CloseAction action, Instant now) override {
        require(readerId == *reader.readerId && loanId == state_.loan.loanId && now == state_.now,
                "wrong conditional close arguments");
        if (state_.step("close")) { return Failure{state_.failure}; }
        auto result = state_.loan;
        if (action == CloseAction::cancel) {
            result.status = LoanStatus::cancelled;
            result.cancelledAt = now;
        } else {
            result.status = LoanStatus::returned;
            result.returnedAt = now;
        }
        result.isOverdue = false;
        if (state_.inconsistentCopy) { ++result.copyId; }
        return result;
    }
    Result<int> releaseIfOccupied(Id copyId) override {
        require(copyId == state_.loan.copyId, "released another copy");
        if (state_.step("release")) { return Failure{state_.failure}; }
        return state_.released;
    }
    Result<Done> commit() override {
        if (state_.step("commit")) { return Failure{state_.failure}; }
        return Done{};
    }
    void rollback() noexcept override { state_.step("rollback"); }
private:
    State& state_;
};

struct Store final : ILoanStore {
    State state;
    Result<std::unique_ptr<ILoanTransaction>> begin(const Principal& actor) override {
        require(actor.readerId == reader.readerId && actor.accountId == reader.accountId &&
                actor.accountVersion == reader.accountVersion, "actor version not forwarded");
        if (state.step("begin")) { return Failure{state.failure}; }
        return std::make_unique<TestTransaction>(state);
    }
    Result<Page<Loan>> listForReader(Id readerId, const MyQuery& query) override {
        require(readerId == *reader.readerId && query.includeCancelled, "invalid reader scope");
        state.step("mine");
        return Page<Loan>{query.filters.paging, 0, {}};
    }
    Result<Loan> findForReader(Id readerId, Id loanId) override {
        require(readerId == *reader.readerId && loanId == state.loan.loanId, "wrong reader detail");
        state.step("detail");
        return state.loan;
    }
    Result<Page<Loan>> listForAdmin(const AdminQuery& query) override {
        require(query.readerId == reader.readerId, "admin filter missing");
        state.step("admin");
        return Page<Loan>{query.filters.paging, 1, {state.loan}};
    }
    Result<Loan> findForAdmin(Id loanId) override {
        require(loanId == state.loan.loanId, "wrong admin detail");
        state.step("all");
        return state.loan;
    }
    LoanService service{*this};
};

void testPermissions() {
    Store store;
    auto& service = store.service;
    for (const auto& invalid : {admin, Principal{2, Role::reader, {}}, Principal{2, Role::reader, -1},
                                Principal{0, Role::reader, 1}}) {
        rejects(service.borrowBook(invalid, 22), ErrorCode::forbidden);
        rejects(service.cancelLoan(invalid, 101), ErrorCode::forbidden);
        rejects(service.returnLoan(invalid, 101), ErrorCode::forbidden);
        rejects(service.getMyLoan(invalid, 101), ErrorCode::forbidden);
        rejects(service.listMyLoans(invalid, {}), ErrorCode::forbidden);
    }
    rejects(service.listAllLoans(reader, {}), ErrorCode::forbidden);
    rejects(service.getAnyLoan({1, Role::admin, 12}, 101), ErrorCode::forbidden);
    rejects(service.borrowBook(reader, 0), ErrorCode::invalidArgument);
    rejects(service.returnLoan(reader, -1), ErrorCode::invalidArgument);
    rejects(service.cancelLoan(reader, 0), ErrorCode::invalidArgument);
    rejects(service.getMyLoan(reader, -1), ErrorCode::invalidArgument);
    rejects(service.getAnyLoan(admin, 0), ErrorCode::invalidArgument);
    rejects(service.listAllLoans(admin, {{}, 0}), ErrorCode::invalidArgument);
    rejects(service.listMyLoans(reader, {{{0, 20}, {}, {}, {}}}), ErrorCode::invalidArgument);
    rejects(service.listMyLoans(reader, {{{1, 101}, {}, {}, {}}}), ErrorCode::invalidArgument);
    rejects(service.listAllLoans(admin, {{{1, 1}, 0, {}, {}}, {}}), ErrorCode::invalidArgument);
    rejects(service.listAllLoans(admin, {{{1, 1}, {}, -1, {}}, {}}), ErrorCode::invalidArgument);
    require(store.state.steps.empty(), "invalid request reached persistence");
    require(std::get<Page<Loan>>(service.listMyLoans(reader, {{}, true})).total == 0, "reader list");
    require(std::get<Loan>(service.getMyLoan(reader, 101)).readerId == 12, "reader detail");
    require(std::get<Page<Loan>>(service.listAllLoans(admin, {{}, 12})).total == 1, "admin list");
    require(std::get<Loan>(service.getAnyLoan(admin, 101)).readerId == 12, "admin detail");
    require(store.state.steps == "mine detail admin all ", "wrong query type");
}

void testBorrow() {
    Store store;
    auto& state = store.state;
    auto& service = store.service;
    for (const auto count : {2, 3}) {
        state.count = count;
        rejects(service.borrowBook(reader, 22), ErrorCode::borrowLimitReached);
        require(state.steps == "begin lock count rollback ", "quota checked too late");
        state.steps.clear();
    }
    state.rule.isActive = false;
    rejects(service.borrowBook(reader, 22), ErrorCode::readerInactive);
    require(state.steps == "begin lock rollback ", "inactive request attempted allocation");
    state = State{};
    state.failAt = "claim";
    state.failure = ErrorCode::noAvailableCopy;
    rejects(service.borrowBook(reader, 22), ErrorCode::noAvailableCopy);
    require(state.steps == "begin lock count claim rollback ", "unavailable inventory was used");
    state = State{};
    state.rule.borrowPeriodDays = std::numeric_limits<std::int16_t>::max();
    state.rule.currentReaderCategoryName = "超长借期测试";
    const auto result = std::get<Loan>(service.borrowBook(reader, 22));
    require(result.terms.borrowedAt == start && result.terms.dueAt == start + 32767 * 24h &&
            result.terms.borrowPeriodDaysSnapshot == 32767 &&
            result.terms.readerCategorySnapshot == state.rule.currentReaderCategoryName, "wrong historical terms");
    require(state.steps == "begin lock count claim utc insert commit ", "wrong borrow order");
}

void testClosing() {
    for (const auto elapsed : {-1ms, 0ms, 599000ms, 600000ms, 600001ms}) {
        Store store;
        auto& state = store.state;
        state.now += elapsed;
        state.rule.isActive = false;
        state.count = 99;
        const auto outcome = store.service.cancelLoan(reader, 101);
        if (elapsed < 0ms || elapsed > 10min) {
            rejects(outcome, ErrorCode::cancellationWindowExpired);
            require(state.steps == "begin lock own utc rollback ", "late release");
        } else {
            const auto& loan = std::get<Loan>(outcome);
            require(loan.status == LoanStatus::cancelled && loan.cancelledAt == state.now &&
                    state.steps == "begin lock own utc close release commit ", "cancel timing or order");
        }
    }
    for (const auto status : {LoanStatus::returned, LoanStatus::cancelled}) {
        Store store;
        store.state.loan.status = status;
        store.state.now += 240h;
        rejects(store.service.cancelLoan(reader, 101), ErrorCode::loanNotActive);
        rejects(store.service.returnLoan(reader, 101), ErrorCode::loanNotActive);
        require(store.state.steps == "begin lock own rollback begin lock own rollback ", "terminal reclosed");
    }
    Store store;
    store.state.loan.readerId = 5;
    rejects(store.service.returnLoan(reader, 101), ErrorCode::notFound);
    store.state = State{};
    store.state.now += 240h;
    store.state.loan.isOverdue = true;
    store.state.rule.isActive = false;
    const auto result = std::get<Loan>(store.service.returnLoan(reader, 101));
    require(!result.isOverdue && result.status == LoanStatus::returned && result.returnedAt == store.state.now &&
            store.state.steps == "begin lock own utc close release commit ", "overdue return");
}

void testRecovery() {
    for (const auto* action : {"begin", "lock", "count", "claim", "utc", "insert", "commit"}) {
        Store store;
        store.state.failAt = action;
        rejects(store.service.borrowBook(reader, 22), ErrorCode::databaseUnavailable);
        const auto tail = store.state.failAt + (store.state.failAt == "begin" ? " " : " rollback ");
        require(store.state.steps.find(tail) != std::string::npos, "borrow rollback");
    }
    for (const auto* action : {"lock", "own", "utc", "close", "release", "commit"}) {
        Store store;
        store.state.failAt = action;
        rejects(store.service.returnLoan(reader, 101), ErrorCode::databaseUnavailable);
        require(store.state.steps.find(store.state.failAt + " rollback ") != std::string::npos, "return rollback");
    }
    for (const int count : {0, 2}) {
        Store store;
        store.state.released = count;
        rejects(store.service.cancelLoan(reader, 101), ErrorCode::internalError);
        require(store.state.steps == "begin lock own utc close release rollback ", "wrong release count committed");
    }
    Store store;
    store.state.inconsistentCopy = true;
    rejects(store.service.borrowBook(reader, 22), ErrorCode::internalError);
    rejects(store.service.returnLoan(reader, 101), ErrorCode::internalError);
    require(store.state.steps == "begin lock count claim utc insert rollback begin lock own utc close rollback ",
            "inconsistent copy was used");
    store.state = State{};
    store.state.failAt = "commit";
    store.state.failure = ErrorCode::commitUnknown;
    rejects(store.service.borrowBook(reader, 22), ErrorCode::commitUnknown);
    require(store.state.steps == "begin lock count claim utc insert commit ", "ambiguous commit replayed");
}
}  // namespace

int main(int argc, char** argv) {
    if (argc != 2) { return 2; }
    const std::string_view group = argv[1];
    try {
        if (group == "permissions") { testPermissions(); }
        else if (group == "borrow") { testBorrow(); }
        else if (group == "closing") { testClosing(); }
        else if (group == "recovery") { testRecovery(); }
        else { return 2; }
        std::cout << "PASS loans " << group << '\n';
        return 0;
    } catch (const std::exception& error) {
        std::cerr << "FAILED " << group << ' ' << error.what() << '\n';
        return 1;
    }
}
