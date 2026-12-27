#pragma once
#include "books/contracts.hpp"
#include "infra/config.hpp"

namespace library::books {
class SqlBookStore final : public IBookStore {
public:
    explicit SqlBookStore(const DatabaseConfig& config) : config_(config) {}
    Result<Page<Category>> categories(const ListQuery&) override;
    Result<Category> category(Id id) override;
    Result<Category> insertCategory(const Principal&, const std::string&) override;
    Result<Category> renameCategory(const Principal&, Id id, const std::string&) override;
    Result<Done> deleteCategory(const Principal&, Id id) override;
    Result<Page<Book>> books(const BookQuery&) override;
    Result<Book> book(Id id) override;
    Result<Book> insertBookWithCopies(const Principal&, const NewBook&) override;
    Result<Book> updateBook(const Principal&, Id id, const BookInput&) override;
    Result<Done> deleteBook(const Principal&, Id id) override;
    Result<Page<Copy>> copies(const CopyQuery&) override;
    Result<Copy> copy(Id id) override;
    Result<BatchOutcome> processBatch(const Principal&, const CopyBatchRequest&) override;
    Result<Copy> moveCopy(const Principal&, Id id, const std::string& location) override;
    Result<Done> deleteUnusedCopy(const Principal&, Id id) override;
private:
    DatabaseConfig config_;
};
}  // namespace library::books
