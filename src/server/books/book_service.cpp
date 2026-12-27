#include "books/contracts.hpp"
#include "library/validation.hpp"

namespace library::books {
namespace {
bool canReadCatalog(const Principal& actor) {
    return isAdmin(actor) || isReader(actor);
}

// 只校验书号形式，不推测校验位。空白书号统一存为 NULL。
bool normalizeBook(BookInput& book) {
    if (book.bookCategoryId <= 0 || !validText(book.title, 200) || !validText(book.author, 120) ||
        (book.publisher && !validText(*book.publisher, 120))) { return false; }
    if (!book.isbn) { return true; }
    const auto& value = *book.isbn;
    const auto info = inspectText(value);
    if (!info) { return false; }
    if (info->trimmed.empty()) {
        book.isbn.reset();
        return true;
    }
    if (value.size() != 10 && value.size() != 13) { return false; }
    const auto firstOther = value.find_first_not_of("0123456789");
    return firstOther == std::string::npos || (value.size() == 10 && firstOther == 9 && value[9] == 'X');
}

std::optional<Failure> checkCopies(const CopyBatch& input) {
    if (input.quantity <= 0 || !validText(input.shelfLocation, 80)) {
        return Failure{ErrorCode::invalidArgument};
    }
    if (input.quantity > CopyBatchRequest::maxCopies) { return Failure{ErrorCode::batchSizeExceeded}; }
    return {};
}

std::optional<Failure> checkBatch(const CopyBatchRequest& request) {
    if (request.items.empty()) { return Failure{ErrorCode::invalidArgument}; }
    if (request.items.size() > CopyBatchRequest::maxCopies) { return Failure{ErrorCode::batchSizeExceeded}; }
    std::int64_t total = 0;
    int record = 0;
    Failure invalidRows{ErrorCode::invalidBatch};
    for (const auto& item : request.items) {
        ++record;
        if (item.sourceLine <= 0) {
            invalidRows.issues.push_back({record, {}, "sourceLine", "原始行号必须为正整数。"});
        } else if (item.bookId <= 0) {
            invalidRows.issues.push_back({record, item.sourceLine, "bookId", "书目编号必须为正整数。"});
        } else if (item.quantity <= 0) {
            invalidRows.issues.push_back({record, item.sourceLine, "quantity", "册数必须为正整数。"});
        } else if (!validText(item.shelfLocation, 80)) {
            invalidRows.issues.push_back({record, item.sourceLine, "shelfLocation",
                                          "存放位置不可空白，最多 80 个 UTF-16 码元。"});
        } else {
            total += item.quantity;
            if (total > CopyBatchRequest::maxCopies) { return Failure{ErrorCode::batchSizeExceeded}; }
        }
    }
    if (!invalidRows.issues.empty()) { return invalidRows; }
    return {};
}
}  // namespace

BookService::BookService(IBookStore& store) : store_(store) {}

Result<Page<Category>> BookService::listBookCategories(const Principal& actor, const ListQuery& query) {
    if (!canReadCatalog(actor)) { return Failure{ErrorCode::forbidden}; }
    if (!validList(query)) { return Failure{ErrorCode::invalidArgument}; }
    return store_.categories(query);
}

Result<Category> BookService::getBookCategory(const Principal& actor, Id id) {
    if (!canReadCatalog(actor)) { return Failure{ErrorCode::forbidden}; }
    if (id <= 0) { return Failure{ErrorCode::invalidArgument}; }
    return store_.category(id);
}

Result<Category> BookService::createBookCategory(const Principal& actor, const std::string& name) {
    if (!isAdmin(actor)) { return Failure{ErrorCode::forbidden}; }
    if (!validText(name, 60)) { return Failure{ErrorCode::invalidArgument}; }
    return store_.insertCategory(actor, std::string(inspectText(name)->trimmed));
}

Result<Category> BookService::updateBookCategory(const Principal& actor, Id id, const std::string& name) {
    if (!isAdmin(actor)) { return Failure{ErrorCode::forbidden}; }
    if (id <= 0 || !validText(name, 60)) { return Failure{ErrorCode::invalidArgument}; }
    return store_.renameCategory(actor, id, std::string(inspectText(name)->trimmed));
}

Result<Done> BookService::deleteBookCategory(const Principal& actor, Id id) {
    if (!isAdmin(actor)) { return Failure{ErrorCode::forbidden}; }
    if (id <= 0) { return Failure{ErrorCode::invalidArgument}; }
    return store_.deleteCategory(actor, id);
}

Result<Page<Book>> BookService::listBooks(const Principal& actor, const BookQuery& query) {
    if (!canReadCatalog(actor)) { return Failure{ErrorCode::forbidden}; }
    if (!validList(query.list) || query.bookCategoryId.value_or(1) <= 0) {
        return Failure{ErrorCode::invalidArgument};
    }
    return store_.books(query);
}

Result<Book> BookService::getBook(const Principal& actor, Id id) {
    if (!canReadCatalog(actor)) { return Failure{ErrorCode::forbidden}; }
    if (id <= 0) { return Failure{ErrorCode::invalidArgument}; }
    return store_.book(id);
}

Result<Book> BookService::createBook(const Principal& actor, const NewBook& request) {
    if (!isAdmin(actor)) { return Failure{ErrorCode::forbidden}; }
    auto normalized = request;
    if (!normalizeBook(normalized.book)) { return Failure{ErrorCode::invalidArgument}; }
    if (request.initialCopies) {
        if (auto failed = checkCopies(*request.initialCopies)) { return *failed; }
    }
    return store_.insertBookWithCopies(actor, normalized);
}

Result<Book> BookService::updateBook(const Principal& actor, Id id, const BookInput& request) {
    if (!isAdmin(actor)) { return Failure{ErrorCode::forbidden}; }
    auto normalized = request;
    if (id <= 0 || !normalizeBook(normalized)) { return Failure{ErrorCode::invalidArgument}; }
    return store_.updateBook(actor, id, normalized);
}

Result<Done> BookService::deleteBook(const Principal& actor, Id id) {
    if (!isAdmin(actor)) { return Failure{ErrorCode::forbidden}; }
    if (id <= 0) { return Failure{ErrorCode::invalidArgument}; }
    return store_.deleteBook(actor, id);
}

Result<Page<Copy>> BookService::listCopies(const Principal& actor, const CopyQuery& query) {
    if (!isAdmin(actor)) { return Failure{ErrorCode::forbidden}; }
    if (!validPage(query.paging) || query.bookId <= 0) { return Failure{ErrorCode::invalidArgument}; }
    return store_.copies(query);
}

Result<Copy> BookService::getCopy(const Principal& actor, Id id) {
    if (!isAdmin(actor)) { return Failure{ErrorCode::forbidden}; }
    if (id <= 0) { return Failure{ErrorCode::invalidArgument}; }
    return store_.copy(id);
}

Result<std::vector<Copy>> BookService::addCopies(const Principal& actor, Id id, const CopyBatch& input) {
    if (!isAdmin(actor)) { return Failure{ErrorCode::forbidden}; }
    if (id <= 0) { return Failure{ErrorCode::invalidArgument}; }
    if (auto failed = checkCopies(input)) { return *failed; }
    auto result = store_.processBatch(actor, {false, {{id, input.quantity, input.shelfLocation, 1}}});
    if (const auto* error = std::get_if<Failure>(&result)) {
        // 单书目路径精确保留目标不存在的 404 语义。
        if (error->code == ErrorCode::invalidBatch && !error->issues.empty()
            && error->issues.front().field == "bookId") { return Failure{ErrorCode::notFound}; }
        return *error;
    }
    auto* copies = std::get_if<std::vector<Copy>>(&std::get<BatchOutcome>(result));
    if (!copies) { return Failure{ErrorCode::internalError}; }
    return std::move(*copies);
}

Result<BatchOutcome> BookService::batchCopies(const Principal& actor, const CopyBatchRequest& request) {
    if (!isAdmin(actor)) { return Failure{ErrorCode::forbidden}; }
    if (const auto failed = checkBatch(request)) { return *failed; }
    return store_.processBatch(actor, request);
}

Result<Copy> BookService::updateCopy(const Principal& actor, Id id, const std::string& shelfLocation) {
    if (!isAdmin(actor)) { return Failure{ErrorCode::forbidden}; }
    if (id <= 0 || !validText(shelfLocation, 80)) { return Failure{ErrorCode::invalidArgument}; }
    return store_.moveCopy(actor, id, shelfLocation);
}

Result<Done> BookService::deleteCopy(const Principal& actor, Id id) {
    if (!isAdmin(actor)) { return Failure{ErrorCode::forbidden}; }
    if (id <= 0) { return Failure{ErrorCode::invalidArgument}; }
    return store_.deleteUnusedCopy(actor, id);
}
}  // namespace library::books
