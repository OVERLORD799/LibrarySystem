#pragma once
#include "library/domain.hpp"

namespace library::readers {
struct ReaderInput {
    std::string readerNumber, displayName;
    Id readerCategoryId;
    bool isActive;
};
struct Reader { Id readerId; ReaderInput reader; std::string categoryName; };
struct ReaderQuery {
    ListQuery list;
    std::optional<Id> readerCategoryId;
    std::optional<bool> isActive;
};

class IReaderStore {
public:
    virtual ~IReaderStore() = default;
    virtual Result<Page<Category>> categories(const ListQuery&) = 0;
    virtual Result<Category> category(Id categoryId) = 0;
    virtual Result<Category> insertCategory(const std::string& name) = 0;
    virtual Result<Category> renameCategory(Id categoryId, const std::string& name) = 0;
    virtual Result<Done> deleteCategory(Id categoryId) = 0;
    virtual Result<Page<Reader>> readers(const ReaderQuery&) = 0;
    virtual Result<Reader> reader(Id readerId) = 0;
    virtual Result<Reader> insertReader(const ReaderInput&) = 0;
    virtual Result<Reader> updateReader(Id readerId, const ReaderInput&) = 0;
    virtual Result<Done> deleteReaderWithAccount(Id readerId) = 0;  // 无借阅历史才允许整体删除
};

class ReaderService {
public:
    explicit ReaderService(IReaderStore& store);
    Result<Page<Category>> listReaderCategories(const Principal&, const ListQuery&);
    Result<Category> getReaderCategory(const Principal&, Id categoryId);
    Result<Category> createReaderCategory(const Principal&, const std::string& name);
    Result<Category> updateReaderCategory(const Principal&, Id categoryId, const std::string& name);
    Result<Done> deleteReaderCategory(const Principal&, Id categoryId);
    Result<Page<Reader>> listReaders(const Principal&, const ReaderQuery&);
    Result<Reader> getReader(const Principal&, Id readerId);
    Result<Reader> createReader(const Principal&, const ReaderInput&);
    Result<Reader> updateReader(const Principal&, Id readerId, const ReaderInput&);
    Result<Done> deleteReader(const Principal&, Id readerId);
private:
    IReaderStore& store_;
};
class ReaderHandler;
class SqlReaderStore;
}  // namespace library::readers
