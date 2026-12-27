#pragma once
#include "library/domain.hpp"

namespace library::books {
struct BookInput {
    Id bookCategoryId;
    std::string title, author;
    std::optional<std::string> publisher, isbn;
};
struct CopyBatch { int quantity; std::string shelfLocation; };
struct CopyBatchItem { Id bookId; int quantity; std::string shelfLocation; int sourceLine; };
struct CopyBatchRequest {
    static constexpr int maxCopies = 1000;
    bool previewOnly;
    std::vector<CopyBatchItem> items;
};
struct BatchPreview { int recordCount, totalCopies; };
struct NewBook { BookInput book; std::optional<CopyBatch> initialCopies; };
struct Book {
    Id bookId;
    BookInput book;
    std::string categoryName;
    int totalCopies, availableCopies;
};
struct Copy { Id copyId, bookId; std::string shelfLocation; bool isBorrowed; };
using BatchOutcome = std::variant<BatchPreview, std::vector<Copy>>;
struct BookQuery { ListQuery list; std::optional<Id> bookCategoryId; bool availableOnly = false; };
struct CopyQuery { PageRequest paging; Id bookId; std::optional<bool> isBorrowed; };

class IBookStore {
public:
    virtual ~IBookStore() = default;
    virtual Result<Page<Category>> categories(const ListQuery&) = 0;
    virtual Result<Category> category(Id categoryId) = 0;
    virtual Result<Category> insertCategory(const Principal& actor, const std::string& name) = 0;
    virtual Result<Category> renameCategory(const Principal& actor, Id categoryId, const std::string& name) = 0;
    virtual Result<Done> deleteCategory(const Principal& actor, Id categoryId) = 0;
    virtual Result<Page<Book>> books(const BookQuery&) = 0;
    virtual Result<Book> book(Id bookId) = 0;
    virtual Result<Book> insertBookWithCopies(const Principal& actor, const NewBook&) = 0;  // 单次原子操作
    virtual Result<Book> updateBook(const Principal& actor, Id bookId, const BookInput&) = 0;
    virtual Result<Done> deleteBook(const Principal& actor, Id bookId) = 0;
    virtual Result<Page<Copy>> copies(const CopyQuery&) = 0;
    virtual Result<Copy> copy(Id copyId) = 0;
    // GUI 与 CSV 共用。预览无写入，提交时在一个事务内重新校验全部书目。
    virtual Result<BatchOutcome> processBatch(const Principal& actor, const CopyBatchRequest&) = 0;
    virtual Result<Copy> moveCopy(const Principal& actor, Id copyId, const std::string& shelfLocation) = 0;
    virtual Result<Done> deleteUnusedCopy(const Principal& actor, Id copyId) = 0;
};

class BookService {
public:
    explicit BookService(IBookStore& store);
    Result<Page<Category>> listBookCategories(const Principal&, const ListQuery&);
    Result<Category> getBookCategory(const Principal&, Id categoryId);
    Result<Category> createBookCategory(const Principal&, const std::string& name);
    Result<Category> updateBookCategory(const Principal&, Id categoryId, const std::string& name);
    Result<Done> deleteBookCategory(const Principal&, Id categoryId);
    Result<Page<Book>> listBooks(const Principal&, const BookQuery&);
    Result<Book> getBook(const Principal&, Id bookId);
    Result<Book> createBook(const Principal&, const NewBook&);
    Result<Book> updateBook(const Principal&, Id bookId, const BookInput&);
    Result<Done> deleteBook(const Principal&, Id bookId);
    Result<Page<Copy>> listCopies(const Principal&, const CopyQuery&);
    Result<Copy> getCopy(const Principal&, Id copyId);
    Result<std::vector<Copy>> addCopies(const Principal&, Id bookId, const CopyBatch&);
    Result<BatchOutcome> batchCopies(const Principal&, const CopyBatchRequest&);
    Result<Copy> updateCopy(const Principal&, Id copyId, const std::string& shelfLocation);
    Result<Done> deleteCopy(const Principal&, Id copyId);
private:
    IBookStore& store_;
};
class BookHandler;
class SqlBookStore;
}  // namespace library::books
