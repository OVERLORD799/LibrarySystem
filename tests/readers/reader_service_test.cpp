#include "auth/password_hasher.hpp"
#include "readers/contracts.hpp"
#include <iostream>
#include <random>
#include <stdexcept>

using namespace library;
using namespace library::readers;
namespace {
int assertions = 0;
void check(bool value, const char* message) {
    if (!value) { throw std::runtime_error(message); }
    ++assertions;
}

template<class T>
void expectFailure(const Result<T>& result, ErrorCode code) {
    const auto* failure = std::get_if<Failure>(&result);
    check(failure && failure->code == code, "wrong error");
}

// 建档使用真实 AuthService 计算摘要，读者账户写入和失效不得另调认证 Store。
struct UnusedAuthStore final : auth::IAuthStore {
    Result<auth::AccountRecord> findByLogin(const std::string&) override { throw std::logic_error("login"); }
    Result<auth::AccountRecord> findById(Id) override { throw std::logic_error("id"); }
    Result<bool> enablePresetIfUnset(Id, const auth::PasswordHash&) override { throw std::logic_error("preset"); }
    Result<bool> enableSampleIfUnset(Id, const auth::PasswordHash&) override { throw std::logic_error("sample"); }
};

const Principal admin{1, Role::admin, std::nullopt, "adminVersion"};
const Principal owner{2, Role::reader, 18};
const ReaderInput person{"000007", "孟雨", 10, true};
const ReaderCategoryInput rules{"在校生", 2, 30};
const Reader example{18, person, rules.categoryName, person.readerNumber};

struct ReaderStoreSpy final : IReaderStore {
    int calls = 0;
    Result<Done> creationCheck = Done{};
    auth::PasswordHash received;
    Result<ReaderUpdate> changed = ReaderUpdate{example, std::nullopt};
    Result<Id> removed = Id{2};

    Result<Page<ReaderCategory>> categories(const ListQuery& q) override {
        ++calls;
        return Page<ReaderCategory>{q.paging, 0, {}};
    }
    Result<ReaderCategory> category(Id id) override {
        ++calls;
        return ReaderCategory{id, rules};
    }
    Result<ReaderCategory> insertCategory(const Principal&, const ReaderCategoryInput& input) override {
        ++calls;
        return ReaderCategory{10, input};
    }
    Result<ReaderCategory> updateCategory(const Principal&, Id id, const ReaderCategoryInput& input) override {
        ++calls;
        return ReaderCategory{id, input};
    }
    Result<Done> deleteCategory(const Principal&, Id) override {
        ++calls;
        return Done{};
    }
    Result<Page<Reader>> readers(const ReaderQuery& q) override {
        ++calls;
        return Page<Reader>{q.list.paging, 1, {example}};
    }
    Result<Reader> reader(Id) override {
        ++calls;
        return example;
    }
    Result<Done> checkCreation(const ReaderInput&) override {
        ++calls;
        return creationCheck;
    }
    Result<Reader> insertReaderWithAccount(const Principal& actor, const ReaderInput& input,
                                            const auth::PasswordHash& hash) override {
        ++calls;
        check(actor.accountVersion == admin.accountVersion && input.readerNumber == person.readerNumber,
              "actor version or reader number lost");
        received = hash;
        return example;
    }
    Result<ReaderUpdate> updateReader(const Principal&, Id, const ReaderInput&) override {
        ++calls;
        return changed;
    }
    Result<Id> deleteReaderWithAccount(const Principal&, Id) override {
        ++calls;
        return removed;
    }
};

void accessAndInput(ReaderService& service, ReaderStoreSpy& store) {
    for (const auto& actor : {owner, Principal{1, Role::admin, 18}, Principal{0, Role::admin, {}}}) {
        expectFailure(service.listReaderCategories(actor, {}), ErrorCode::forbidden);
        expectFailure(service.getReaderCategory(actor, 10), ErrorCode::forbidden);
        expectFailure(service.createReaderCategory(actor, rules), ErrorCode::forbidden);
        expectFailure(service.updateReaderCategory(actor, 10, rules), ErrorCode::forbidden);
        expectFailure(service.deleteReaderCategory(actor, 10), ErrorCode::forbidden);
        expectFailure(service.listReaders(actor, {}), ErrorCode::forbidden);
        expectFailure(service.getReader(actor, 18), ErrorCode::forbidden);
        expectFailure(service.createReader(actor, {person, {}}), ErrorCode::forbidden);
        expectFailure(service.updateReader(actor, 18, person), ErrorCode::forbidden);
        expectFailure(service.deleteReader(actor, 18), ErrorCode::forbidden);
    }
    const auto invalid = ErrorCode::invalidArgument;
    expectFailure(service.listReaderCategories(admin, {{0, 20}, {}}), invalid);
    expectFailure(service.getReaderCategory(admin, 0), invalid);
    expectFailure(service.createReaderCategory(admin, {"　\t", 1, 1}), invalid);
    expectFailure(service.createReaderCategory(admin, {"文史类", 0, 1}), invalid);
    expectFailure(service.updateReaderCategory(admin, 1, {"理科", 1, -1}), invalid);
    expectFailure(service.updateReaderCategory(admin, 1, {std::string(59, 'x') + "😀", 1, 1}), invalid);
    expectFailure(service.deleteReaderCategory(admin, -1), invalid);
    expectFailure(service.listReaders(admin, {{{1, 101}, {}}, {}, {}}), invalid);
    expectFailure(service.listReaders(admin, {{}, 0, false}), invalid);
    expectFailure(service.listReaders(admin, {{{}, " "}, {}, {}}), invalid);
    expectFailure(service.getReader(admin, 0), invalid);
    expectFailure(service.createReader(admin, {person, {}}), invalid);
    expectFailure(service.updateReader(admin, 18, {"　", "张", 1, false}), invalid);
    expectFailure(service.updateReader(admin, 18, {std::string(31, 'a') + "😀", "张", 1, false}), invalid);
    expectFailure(service.updateReader(admin, 18, {"5", std::string(81, 'x'), 1, true}), invalid);
    expectFailure(service.updateReader(admin, 18, {"5", "陈", 0, true}), invalid);
    expectFailure(service.deleteReader(admin, -1), invalid);
    check(store.calls == 0, "rejected request reached store");
    check(std::get<ReaderCategory>(service.createReaderCategory(admin, {"教师", 1, 32767})).rules.borrowPeriodDays
          == 32767, "smallint boundary");
    check(std::get<ReaderCategory>(service.updateReaderCategory(admin, 10, {"教师", 32767, 1})).rules.maxBorrowCount
          == 32767, "smallint boundary");
    check(std::get<Page<Reader>>(service.listReaders(admin, {})).items.front().reader.readerNumber
          == "000007", "leading zeroes");
}

void creation(ReaderService& service, ReaderStoreSpy& store, const auth::PasswordHasher& hasher) {
    const ReaderCreate input{person, "  " + std::to_string(std::random_device{}()) + "读者  "};
    const auto before = store.calls;
    store.creationCheck = Failure{ErrorCode::duplicateLoginName};
    expectFailure(service.createReader(admin, input), ErrorCode::duplicateLoginName);
    check(store.calls == before + 1 && store.received.encoded.empty(), "failed preflight wrote data");
    store.creationCheck = Done{};
    check(std::get<Reader>(service.createReader(admin, input)).readerId == 18, "sync reader creation");
    check(store.calls == before + 3 && hasher.validEncoding(store.received), "expected hash before insertion");
    check(std::get<bool>(hasher.verify(input.initialPassword, store.received)), "password was modified");
}

void sessions(ReaderService& service, ReaderStoreSpy& store, auth::SessionRegistry& registry) {
    const auto now = auth::utcNow();
    const auto issue = [&](const Principal& who, const std::string& version) {
        return std::get<auth::Session>(registry.issue(who, version, now)).accessToken;
    };
    const auto active = [&](const std::string& value) {
        return std::holds_alternative<auth::SessionState>(registry.lookup(value, now));
    };
    const auto first = issue(owner, "old"), second = issue(owner, "old"), other = issue(admin, "old");
    auto renamed = person;
    renamed.readerNumber = "000008";
    auto edited = person;
    edited.isActive = false;
    check(std::holds_alternative<Reader>(service.updateReader(admin, 18, edited)) && active(first),
          "ordinary profile edit terminated session");

    for (const auto issueCode : {ErrorCode::duplicateLoginName, ErrorCode::commitUnknown}) {
        store.changed = Failure{issueCode};
        expectFailure(service.updateReader(admin, 18, renamed), issueCode);
        check(active(first) && active(second), "unconfirmed change removed sessions");
    }
    // 模拟改号提交后、旧版本失效通知之前登录的新会话。
    const auto newer = issue(owner, "new");
    store.changed = ReaderUpdate{{18, renamed, rules.categoryName, renamed.readerNumber}, 2, "old"};
    check(std::get<Reader>(service.updateReader(admin, 18, renamed)).readerId == 18, "identity changed");
    check(!active(first) && !active(second) && active(newer) && active(other), "wrong session set revoked");
    store.removed = Failure{ErrorCode::inUse};
    expectFailure(service.deleteReader(admin, 18), ErrorCode::inUse);
    check(active(newer), "failed deletion revoked session");
    store.removed = Id{2};
    check(std::holds_alternative<Done>(service.deleteReader(admin, 18)), "delete not acknowledged");
    check(!active(newer) && active(other), "deletion affected unrelated session");
}
}  // namespace

int main() {
    try {
        UnusedAuthStore authStore;
        auth::SessionRegistry registry;
        auth::PasswordHasher hasher;
        auth::AuthService identity(authStore, registry, hasher);
        ReaderStoreSpy store;
        ReaderService service(store, identity);
        accessAndInput(service, store);
        creation(service, store, hasher);
        sessions(service, store, registry);
        std::cout << "readers service PASS assertions=" << assertions << '\n';
        return 0;
    } catch (const std::exception& error) {
        std::cerr << "readers service failed: " << error.what() << '\n';
        return 1;
    }
}
