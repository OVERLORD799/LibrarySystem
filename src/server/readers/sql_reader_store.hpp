#pragma once
#include "infra/config.hpp"
#include "readers/contracts.hpp"

namespace library::readers {
class SqlReaderStore final : public IReaderStore {
public:
    explicit SqlReaderStore(const DatabaseConfig& config) : config_(config) {}
    Result<Page<ReaderCategory>> categories(const ListQuery&) override;
    Result<ReaderCategory> category(Id) override;
    Result<ReaderCategory> insertCategory(const Principal&, const ReaderCategoryInput&) override;
    Result<ReaderCategory> updateCategory(const Principal&, Id, const ReaderCategoryInput&) override;
    Result<Done> deleteCategory(const Principal&, Id) override;
    Result<Page<Reader>> readers(const ReaderQuery&) override;
    Result<Reader> reader(Id) override;
    Result<Done> checkCreation(const ReaderInput&) override;
    Result<Reader> insertReaderWithAccount(const Principal&, const ReaderInput&, const auth::PasswordHash&) override;
    Result<ReaderUpdate> updateReader(const Principal&, Id, const ReaderInput&) override;
    Result<Id> deleteReaderWithAccount(const Principal&, Id) override;
private:
    DatabaseConfig config_;
};
}  // namespace library::readers
