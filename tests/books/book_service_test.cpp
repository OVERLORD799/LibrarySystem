#include "books/contracts.hpp"
#include <iostream>
#include <stdexcept>

using namespace library;
using namespace library::books;
namespace {
class Capture final : public IBookStore {
public:
    int calls = 0;
    NewBook newBook{};
    CopyBatchRequest batch{};
    Result<Page<Category>> categories(const ListQuery& input) override {
        ++calls;
        return Page<Category>{input.paging, 0, {}};
    }
    Result<Category> category(Id) override { return reject(); }
    Result<Category> insertCategory(const Principal&, const std::string& name) override {
        ++calls;
        return Category{1, name};
    }
    Result<Category> renameCategory(const Principal&, Id, const std::string&) override { return reject(); }
    Result<Done> deleteCategory(const Principal&, Id) override { return reject(); }
    Result<Page<Book>> books(const BookQuery&) override { return reject(); }
    Result<Book> book(Id) override { return reject(); }
    Result<Book> insertBookWithCopies(const Principal&, const NewBook& input) override {
        ++calls;
        newBook = input;
        return Book{2, input.book, "分类", 0, 0};
    }
    Result<Book> updateBook(const Principal&, Id, const BookInput&) override { return reject(); }
    Result<Done> deleteBook(const Principal&, Id) override { return reject(); }
    Result<Page<Copy>> copies(const CopyQuery&) override { return reject(); }
    Result<Copy> copy(Id) override { return reject(); }
    Result<BatchOutcome> processBatch(const Principal&, const CopyBatchRequest& input) override {
        ++calls;
        batch = input;
        if (batch.items.front().bookId == 8) {
            return Failure{ErrorCode::invalidBatch, {{1, 1, "bookId", "书目不存在。"}}};
        }
        if (batch.previewOnly) { return BatchOutcome{BatchPreview{1, batch.items.front().quantity}}; }
        return BatchOutcome{std::vector<Copy>{{3, 2, "库", false}}};
    }
    Result<Copy> moveCopy(const Principal&, Id, const std::string&) override { return reject(); }
    Result<Done> deleteUnusedCopy(const Principal&, Id) override { return reject(); }
private:
    Failure reject() {
        throw std::runtime_error("validation reached persistence unexpectedly");
    }
};

void check(bool condition, const char* description) {
    if (!condition) { throw std::runtime_error(description); }
}

template<class T>
Failure failed(const Result<T>& result, ErrorCode expected = ErrorCode::invalidArgument) {
    auto* error = std::get_if<Failure>(&result);
    check(error && error->code == expected, "wrong error or unexpected success");
    return *error;
}

void exercise() {
    Capture store;
    BookService service(store);
    const Principal admin{1, Role::admin, {}}, reader{2, Role::reader, 2};
    NewBook book{{1, "古典文学", "张三", {}, {}}, {}};
    failed(service.getBook({1, Role::reader, {}}, 1), ErrorCode::forbidden);
    failed(service.listBookCategories({1, Role::admin, 2}, {}), ErrorCode::forbidden);
    failed(service.createBookCategory(reader, "法律"), ErrorCode::forbidden);
    failed(service.updateBookCategory(reader, 1, "法律"), ErrorCode::forbidden);
    failed(service.deleteBookCategory(reader, 1), ErrorCode::forbidden);
    failed(service.createBook(reader, book), ErrorCode::forbidden);
    failed(service.updateBook(reader, 1, book.book), ErrorCode::forbidden);
    failed(service.deleteBook(reader, 1), ErrorCode::forbidden);
    failed(service.listCopies(reader, {{}, 1, {}}), ErrorCode::forbidden);
    failed(service.getCopy(reader, 1), ErrorCode::forbidden);
    failed(service.addCopies(reader, 1, {1, "库"}), ErrorCode::forbidden);
    failed(service.updateCopy(reader, 1, "库"), ErrorCode::forbidden);
    failed(service.deleteCopy(reader, 1), ErrorCode::forbidden);
    failed(service.batchCopies(reader, {}), ErrorCode::forbidden);

    failed(service.getBookCategory(admin, 0));
    failed(service.deleteBookCategory(admin, -1));
    failed(service.createBookCategory(admin, " \t　"));
    failed(service.updateBookCategory(admin, 1, std::string(59, 'a') + "📕"));
    failed(service.listBookCategories(admin, {{0, 20}, {}}));
    failed(service.listBooks(admin, {{{1, 101}, {}}, {}, false}));
    failed(service.listBooks(admin, {{{}, " "}, {}, false}));
    failed(service.listBooks(admin, {{}, 0, false}));
    failed(service.getBook(reader, -1));
    failed(service.deleteBook(admin, 0));
    failed(service.listCopies(admin, {{}, -1, {}}));
    failed(service.updateCopy(admin, 1, std::string(79, 'a') + "📕"));
    failed(service.getCopy(admin, 0));
    failed(service.deleteCopy(admin, 0));
    failed(service.addCopies(admin, 1, {-1, "库"}));
    failed(service.addCopies(admin, 1, {1001, "库"}), ErrorCode::batchSizeExceeded);
    failed(service.batchCopies(admin, {}));
    failed(service.batchCopies(admin, {false, {{1, 1, "库", 2}, {1, 2147483647, "库", 4}}}),
           ErrorCode::batchSizeExceeded);

    const auto issue = failed(service.batchCopies(admin, {true, {{1, 2, "库", 1}, {0, 1, "库", 4},
                              {1, 0, "库", 5}, {1, 1, "　", 6}, {1, 1, "库", -1}}}), ErrorCode::invalidBatch);
    check(issue.issues.size() == 4 && issue.issues.front().recordNumber == 2 &&
          issue.issues.front().sourceLine == 4 && !issue.issues.back().sourceLine, "batch issue locations");

    for (const auto* isbn : {"123456789x", "978-8", "X123456789", "123456789012X", "123456789X "}) {
        book.book.isbn = isbn;
        failed(service.createBook(admin, book));
    }
    book.book.isbn = "123456789X";
    book.initialCopies = CopyBatch{0, "架"};
    failed(service.createBook(admin, book));
    book.initialCopies = CopyBatch{1001, "架"};
    failed(service.createBook(admin, book), ErrorCode::batchSizeExceeded);
    check(store.calls == 0, "invalid input should not reach Store");

    check(std::holds_alternative<Page<Category>>(service.listBookCategories(reader, {})), "reader catalog");
    check(std::get<Category>(service.createBookCategory(admin, " 测试　")).categoryName == "测试", "trimmed name");
    book.initialCopies = CopyBatch{1000, "架"};
    check(std::get<Book>(service.createBook(admin, book)).book.isbn == "123456789X" &&
          store.newBook.initialCopies->quantity == 1000, "new book and initial copies");
    book.book.isbn = " 　\t";
    check(!std::get<Book>(service.createBook(admin, book)).book.isbn, "blank ISBN");
    check(std::get<std::vector<Copy>>(service.addCopies(admin, 2, {1, "库"})).front().copyId == 3 &&
          store.batch.items.size() == 1 && store.batch.items.front().sourceLine == 1 && !store.batch.previewOnly,
          "single book batch");
    failed(service.addCopies(admin, 8, {1, "库"}), ErrorCode::notFound);
    const auto preview = service.batchCopies(admin, {true, {{2, 1000, "库", 2}}});
    check(std::get<BatchPreview>(std::get<BatchOutcome>(preview)).totalCopies == 1000, "preview");
    check(store.calls == 7, "validated calls");
}
}  // namespace

int main() {
    try {
        exercise();
        std::cout << "PASS books service permissions, UTF-16, ISBN, single and batch validation\n";
        return 0;
    } catch (const std::exception& error) {
        std::cerr << "FAILED " << error.what() << '\n';
        return 1;
    }
}
