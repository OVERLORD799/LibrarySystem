#include "books/book_handler.hpp"
#include "infra/business_http.hpp"

namespace library::books {
namespace {
using http::Json;
using http::Permission;
using http::Request;
using http::Response;

Json categoryJson(const Category& value) {
    return {{"bookCategoryId", value.categoryId}, {"categoryName", value.categoryName}};
}
Json bookJson(const Book& value) {
    const auto& input = value.book;
    return {{"bookId", value.bookId}, {"bookCategoryId", input.bookCategoryId},
            {"title", input.title}, {"author", input.author},
            {"publisher", input.publisher ? Json(*input.publisher) : Json(nullptr)},
            {"isbn", input.isbn ? Json(*input.isbn) : Json(nullptr)},
            {"categoryName", value.categoryName},
            {"totalCopies", value.totalCopies}, {"availableCopies", value.availableCopies}};
}
Json copyJson(const Copy& value) {
    return {{"copyId", value.copyId}, {"bookId", value.bookId},
            {"shelfLocation", value.shelfLocation}, {"isBorrowed", value.isBorrowed}};
}
Json createdCopies(const std::vector<Copy>& copies) {
    auto items = Json::array();
    for (const auto& copy : copies) { items.push_back(copyJson(copy)); }
    return {{"copies", std::move(items)}};
}
std::optional<std::string> nullableText(const Json& value) {
    if (value.is_null()) { return {}; }
    return http::string(value);
}
BookInput parseBook(const Json& body, bool allowCopies) {
    http::fields(body, {"bookCategoryId", "title", "author", "publisher", "isbn"},
                 allowCopies ? http::Fields{"initialCopies"} : http::Fields{});
    return {http::positive(body.at("bookCategoryId")), http::string(body.at("title")),
            http::string(body.at("author")), nullableText(body.at("publisher")), nullableText(body.at("isbn"))};
}
CopyBatch parseCopies(const Json& body) {
    http::fields(body, {"quantity", "shelfLocation"});
    return {http::positive(body.at("quantity")), http::string(body.at("shelfLocation"))};
}

CopyBatchRequest parseBatch(const Json& body) {
    http::fields(body, {"previewOnly", "items"});
    CopyBatchRequest request{http::boolean(body.at("previewOnly")), {}};
    const auto& items = body.at("items");
    if (!items.is_array() || items.empty()) { http::invalid(); }
    if (items.size() > CopyBatchRequest::maxCopies) { throw Failure{ErrorCode::batchSizeExceeded}; }
    Failure invalidRows{ErrorCode::invalidBatch};
    int record = 0;
    for (const auto& row : items) {
        ++record;
        std::optional<int> line;
        const char* field = "sourceLine";
        const char* reason = "原始行号必须为正整数。";
        try {
            if (!row.is_object() || !row.contains("sourceLine")) { http::invalid(); }
            line = http::positive(row.at("sourceLine"));
            field = "bookId";
            reason = "必须填写正整数书目编号。";
            if (!row.contains("bookId")) { http::invalid(); }
            const Id bookId = http::positive(row.at("bookId"));
            field = "quantity";
            reason = "必须填写正整数册数。";
            if (!row.contains("quantity")) { http::invalid(); }
            const auto quantity = http::positive(row.at("quantity"));
            field = "shelfLocation";
            reason = "必须填写文本形式的存放位置。";
            if (!row.contains("shelfLocation")) { http::invalid(); }
            auto location = http::string(row.at("shelfLocation"));
            field = "items";
            reason = "记录包含不支持的字段。";
            http::fields(row, {"bookId", "quantity", "shelfLocation", "sourceLine"});
            request.items.push_back({bookId, quantity, std::move(location), *line});
        } catch (const Failure&) {
            invalidRows.issues.push_back({record, line, field, reason});
        }
    }
    if (!invalidRows.issues.empty()) { throw invalidRows; }
    return request;
}
}  // namespace

void BookHandler::registerRoutes(httplib::Server& server) const {
    http::route(server, auth_, "GET", "/api/book-categories", Permission::catalog, false,
        {"page", "pageSize", "keyword"},
        [this](const Principal& actor, const Request& req, const Json&, Response& res) {
            const ListQuery query{http::paging(req), http::keyword(req)};
            http::respond(res, service_.listBookCategories(actor, query),
                          [](const Page<Category>& data) { return http::page(data, categoryJson); });
        });
    http::route(server, auth_, "POST", "/api/book-categories", Permission::admin, true, {},
        [this](const Principal& actor, const Request&, const Json& body, Response& res) {
            http::fields(body, {"categoryName"});
            http::respond(res, service_.createBookCategory(actor, http::string(body.at("categoryName"))),
                          categoryJson, 201);
        });
    http::route(server, auth_, "GET", "/api/book-categories/:bookCategoryId", Permission::catalog, false, {},
        [this](const Principal& actor, const Request& req, const Json&, Response& res) {
            http::respond(res, service_.getBookCategory(actor, http::pathId(req, "bookCategoryId")), categoryJson);
        });
    http::route(server, auth_, "PUT", "/api/book-categories/:bookCategoryId", Permission::admin, true, {},
        [this](const Principal& actor, const Request& req, const Json& body, Response& res) {
            http::fields(body, {"categoryName"});
            const auto id = http::pathId(req, "bookCategoryId");
            http::respond(res, service_.updateBookCategory(actor, id, http::string(body.at("categoryName"))),
                          categoryJson);
        });
    http::route(server, auth_, "DELETE", "/api/book-categories/:bookCategoryId", Permission::admin, false, {},
        [this](const Principal& actor, const Request& req, const Json&, Response& res) {
            http::respond(res, service_.deleteBookCategory(actor, http::pathId(req, "bookCategoryId")));
        });

    http::route(server, auth_, "GET", "/api/books", Permission::catalog, false,
        {"page", "pageSize", "keyword", "bookCategoryId", "availableOnly"},
        [this](const Principal& actor, const Request& req, const Json&, Response& res) {
            const BookQuery query{{http::paging(req), http::keyword(req)}, http::optionalId(req, "bookCategoryId"),
                                  http::optionalBool(req, "availableOnly").value_or(false)};
            http::respond(res, service_.listBooks(actor, query),
                          [](const Page<Book>& data) { return http::page(data, bookJson); });
        });
    http::route(server, auth_, "POST", "/api/books", Permission::admin, true, {},
        [this](const Principal& actor, const Request&, const Json& body, Response& res) {
            NewBook input{parseBook(body, true), {}};
            if (body.contains("initialCopies")) { input.initialCopies = parseCopies(body.at("initialCopies")); }
            http::respond(res, service_.createBook(actor, input), bookJson, 201);
        });
    http::route(server, auth_, "GET", "/api/books/:bookId", Permission::catalog, false, {},
        [this](const Principal& actor, const Request& req, const Json&, Response& res) {
            http::respond(res, service_.getBook(actor, http::pathId(req, "bookId")), bookJson);
        });
    http::route(server, auth_, "PUT", "/api/books/:bookId", Permission::admin, true, {},
        [this](const Principal& actor, const Request& req, const Json& body, Response& res) {
            http::respond(res, service_.updateBook(actor, http::pathId(req, "bookId"), parseBook(body, false)),
                          bookJson);
        });
    http::route(server, auth_, "DELETE", "/api/books/:bookId", Permission::admin, false, {},
        [this](const Principal& actor, const Request& req, const Json&, Response& res) {
            http::respond(res, service_.deleteBook(actor, http::pathId(req, "bookId")));
        });

    http::route(server, auth_, "GET", "/api/books/:bookId/copies", Permission::admin, false,
        {"page", "pageSize", "isBorrowed"},
        [this](const Principal& actor, const Request& req, const Json&, Response& res) {
            const CopyQuery query{http::paging(req), http::pathId(req, "bookId"),
                                  http::optionalBool(req, "isBorrowed")};
            http::respond(res, service_.listCopies(actor, query),
                          [](const Page<Copy>& data) { return http::page(data, copyJson); });
        });
    http::route(server, auth_, "POST", "/api/books/:bookId/copies", Permission::admin, true, {},
        [this](const Principal& actor, const Request& req, const Json& body, Response& res) {
            http::respond(res, service_.addCopies(actor, http::pathId(req, "bookId"), parseCopies(body)),
                          createdCopies, 201);
        });
    http::route(server, auth_, "POST", "/api/copies/batch", Permission::admin, true, {},
        [this](const Principal& actor, const Request&, const Json& body, Response& res) {
            const auto result = service_.batchCopies(actor, parseBatch(body));
            if (const auto* failure = std::get_if<Failure>(&result)) { return http::fail(res, *failure); }
            const auto& outcome = std::get<BatchOutcome>(result);
            if (const auto* preview = std::get_if<BatchPreview>(&outcome)) {
                return http::send(res, {{"recordCount", preview->recordCount}, {"totalCopies", preview->totalCopies}});
            }
            http::send(res, createdCopies(std::get<std::vector<Copy>>(outcome)), 201);
        });
    http::route(server, auth_, "GET", "/api/copies/:copyId", Permission::admin, false, {},
        [this](const Principal& actor, const Request& req, const Json&, Response& res) {
            http::respond(res, service_.getCopy(actor, http::pathId(req, "copyId")), copyJson);
        });
    http::route(server, auth_, "PUT", "/api/copies/:copyId", Permission::admin, true, {},
        [this](const Principal& actor, const Request& req, const Json& body, Response& res) {
            http::fields(body, {"shelfLocation"});
            http::respond(res, service_.updateCopy(actor, http::pathId(req, "copyId"),
                          http::string(body.at("shelfLocation"))), copyJson);
        });
    http::route(server, auth_, "DELETE", "/api/copies/:copyId", Permission::admin, false, {},
        [this](const Principal& actor, const Request& req, const Json&, Response& res) {
            http::respond(res, service_.deleteCopy(actor, http::pathId(req, "copyId")));
        });
}
}  // namespace library::books
