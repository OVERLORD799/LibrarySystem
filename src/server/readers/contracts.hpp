#pragma once
#include "auth/contracts.hpp"

namespace library::readers {
struct ReaderCategoryInput {
    std::string categoryName;
    std::int16_t maxBorrowCount, borrowPeriodDays;
};
struct ReaderCategory { Id readerCategoryId; ReaderCategoryInput rules; };
struct ReaderInput {
    std::string readerNumber, displayName;
    Id readerCategoryId;
    bool isActive;
};
struct ReaderCreate { ReaderInput reader; std::string initialPassword; };
struct Reader {
    Id readerId;
    ReaderInput reader;
    std::string currentReaderCategoryName, loginName;
};
// R4 改号与改登录名同事务。只有确认提交后，才按返回的账户撤销旧会话。
struct ReaderUpdate {
    Reader reader;
    std::optional<Id> invalidateAccountId;
    std::string previousVersion{};
};
struct ReaderQuery {
    ListQuery list;
    std::optional<Id> readerCategoryId;
    std::optional<bool> isActive;
};

class IReaderStore {
public:
    virtual ~IReaderStore() = default;
    virtual Result<Page<ReaderCategory>> categories(const ListQuery&) = 0;
    virtual Result<ReaderCategory> category(Id categoryId) = 0;
    virtual Result<ReaderCategory> insertCategory(const Principal& actor, const ReaderCategoryInput&) = 0;
    virtual Result<ReaderCategory> updateCategory(const Principal& actor, Id categoryId, const ReaderCategoryInput&) = 0;
    virtual Result<Done> deleteCategory(const Principal& actor, Id categoryId) = 0;
    virtual Result<Page<Reader>> readers(const ReaderQuery&) = 0;
    virtual Result<Reader> reader(Id readerId) = 0;
    virtual Result<Done> checkCreation(const ReaderInput&) = 0;
    // 由服务端取 readerNumber 作为登录名，固定 READER。写入两表只开一个事务。
    virtual Result<Reader> insertReaderWithAccount(const Principal& actor, const ReaderInput&, const auth::PasswordHash&) = 0;
    virtual Result<ReaderUpdate> updateReader(const Principal& actor, Id readerId, const ReaderInput&) = 0;
    // 无历史才允许删除。提交后返回已删除的 AccountID，供认证模块撤销会话。
    virtual Result<Id> deleteReaderWithAccount(const Principal& actor, Id readerId) = 0;
};

class ReaderService {
public:
    ReaderService(IReaderStore& store, auth::AuthService& auth);
    Result<Page<ReaderCategory>> listReaderCategories(const Principal&, const ListQuery&);
    Result<ReaderCategory> getReaderCategory(const Principal&, Id categoryId);
    Result<ReaderCategory> createReaderCategory(const Principal&, const ReaderCategoryInput&);
    Result<ReaderCategory> updateReaderCategory(const Principal&, Id categoryId, const ReaderCategoryInput&);
    Result<Done> deleteReaderCategory(const Principal&, Id categoryId);
    Result<Page<Reader>> listReaders(const Principal&, const ReaderQuery&);
    Result<Reader> getReader(const Principal&, Id readerId);
    Result<Reader> createReader(const Principal&, const ReaderCreate&);
    Result<Reader> updateReader(const Principal&, Id readerId, const ReaderInput&);
    Result<Done> deleteReader(const Principal&, Id readerId);
private:
    IReaderStore& store_;
    auth::AuthService& auth_;
};
class ReaderHandler;
class SqlReaderStore;
}  // namespace library::readers
