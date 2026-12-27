#include "readers/contracts.hpp"
#include "library/validation.hpp"

namespace library::readers {
namespace {
bool validRules(const ReaderCategoryInput& input) {
    return validText(input.categoryName, 60) && input.maxBorrowCount > 0 && input.borrowPeriodDays > 0;
}
bool validProfile(const ReaderInput& input) {
    return input.readerCategoryId > 0 && validText(input.readerNumber, 32) && validText(input.displayName, 80);
}
}  // namespace

ReaderService::ReaderService(IReaderStore& store, auth::AuthService& auth) : store_(store), auth_(auth) {}

Result<Page<ReaderCategory>> ReaderService::listReaderCategories(const Principal& actor, const ListQuery& query) {
    if (!isAdmin(actor)) { return Failure{ErrorCode::forbidden}; }
    if (!validList(query)) { return Failure{ErrorCode::invalidArgument}; }
    return store_.categories(query);
}

Result<ReaderCategory> ReaderService::getReaderCategory(const Principal& actor, Id categoryId) {
    if (!isAdmin(actor)) { return Failure{ErrorCode::forbidden}; }
    if (categoryId <= 0) { return Failure{ErrorCode::invalidArgument}; }
    return store_.category(categoryId);
}

Result<ReaderCategory> ReaderService::createReaderCategory(const Principal& actor, const ReaderCategoryInput& input) {
    if (!isAdmin(actor)) { return Failure{ErrorCode::forbidden}; }
    if (!validRules(input)) { return Failure{ErrorCode::invalidArgument}; }
    return store_.insertCategory(actor, input);
}

Result<ReaderCategory> ReaderService::updateReaderCategory(const Principal& actor, Id categoryId,
                                                           const ReaderCategoryInput& input) {
    if (!isAdmin(actor)) { return Failure{ErrorCode::forbidden}; }
    if (categoryId <= 0 || !validRules(input)) { return Failure{ErrorCode::invalidArgument}; }
    return store_.updateCategory(actor, categoryId, input);
}

Result<Done> ReaderService::deleteReaderCategory(const Principal& actor, Id categoryId) {
    if (!isAdmin(actor)) { return Failure{ErrorCode::forbidden}; }
    if (categoryId <= 0) { return Failure{ErrorCode::invalidArgument}; }
    return store_.deleteCategory(actor, categoryId);
}

Result<Page<Reader>> ReaderService::listReaders(const Principal& actor, const ReaderQuery& query) {
    if (!isAdmin(actor)) { return Failure{ErrorCode::forbidden}; }
    if (!validList(query.list) || query.readerCategoryId.value_or(1) <= 0) {
        return Failure{ErrorCode::invalidArgument};
    }
    return store_.readers(query);
}

Result<Reader> ReaderService::getReader(const Principal& actor, Id readerId) {
    if (!isAdmin(actor)) { return Failure{ErrorCode::forbidden}; }
    if (readerId <= 0) { return Failure{ErrorCode::invalidArgument}; }
    return store_.reader(readerId);
}

Result<Reader> ReaderService::createReader(const Principal& actor, const ReaderCreate& input) {
    if (!isAdmin(actor)) { return Failure{ErrorCode::forbidden}; }
    if (!validProfile(input.reader) || input.initialPassword.empty()) { return Failure{ErrorCode::invalidArgument}; }

    // 预检后释放只读连接。耗时的密码派生不占用事务，提交前由数据层重新保证唯一性及类别存在。
    const auto checked = store_.checkCreation(input.reader);
    if (const auto* error = std::get_if<Failure>(&checked)) { return *error; }
    const auto hashed = auth_.hashInitialPassword(input.initialPassword);
    if (const auto* error = std::get_if<Failure>(&hashed)) { return *error; }
    return store_.insertReaderWithAccount(actor, input.reader, std::get<auth::PasswordHash>(hashed));
}

Result<Reader> ReaderService::updateReader(const Principal& actor, Id readerId, const ReaderInput& input) {
    if (!isAdmin(actor)) { return Failure{ErrorCode::forbidden}; }
    if (readerId <= 0 || !validProfile(input)) { return Failure{ErrorCode::invalidArgument}; }

    auto result = store_.updateReader(actor, readerId, input);
    if (const auto* error = std::get_if<Failure>(&result)) { return *error; }
    auto& change = std::get<ReaderUpdate>(result);
    if (change.invalidateAccountId) {
        // 改号提交后，不能误删使用新编号刚刚登录的会话。
        auth_.invalidateAccount(*change.invalidateAccountId, change.previousVersion);
    }
    return std::move(change.reader);
}

Result<Done> ReaderService::deleteReader(const Principal& actor, Id readerId) {
    if (!isAdmin(actor)) { return Failure{ErrorCode::forbidden}; }
    if (readerId <= 0) { return Failure{ErrorCode::invalidArgument}; }
    const auto result = store_.deleteReaderWithAccount(actor, readerId);
    if (const auto* error = std::get_if<Failure>(&result)) { return *error; }
    auth_.invalidateAccount(std::get<Id>(result));
    return Done{};
}
}  // namespace library::readers
