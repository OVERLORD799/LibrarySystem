#include "books/replies.hpp"
#include <iostream>
#include <stdexcept>

using namespace desktop::books;
namespace {
void check(bool ok, const char* description) {
    if (!ok) { throw std::runtime_error(description); }
}

void details() {
    const QJsonObject category{{"bookCategoryId", 5}, {"categoryName", "历史"}};
    const QJsonObject book{{"bookId", 11}, {"bookCategoryId", 5}, {"title", "明史"}, {"categoryName", "历史"},
                           {"author", "张廷玉"}, {"publisher", QJsonValue::Null}, {"isbn", QJsonValue::Null},
                           {"totalCopies", 3}, {"availableCopies", 1}};
    const QJsonObject copy{{"copyId", 123}, {"bookId", 11}, {"shelfLocation", "C"}, {"isBorrowed", false}};
    auto exercise = [](Resource kind, const QJsonObject& selected, const QString& idField, const QString& path) {
        const auto target = Target::fromSelection(kind, selected);
        QJsonObject input;
        if (kind == Resource::category) { input = {{"categoryName", selected["categoryName"]}}; }
        if (kind == Resource::copy) { input = {{"shelfLocation", selected["shelfLocation"]}}; }
        if (kind == Resource::book) {
            for (const auto* field : {"bookCategoryId", "title", "author", "publisher", "isbn"}) {
                input.insert(field, selected[field]);
            }
        }
        check(target.acceptsWrite(200, selected, input), "matching update reply");
        check(target.path() == path && target.acceptsDetail(200, selected), "valid detail");
        check(!target.acceptsDetail(201, selected), "wrong detail status");
        for (const auto& name : selected.keys()) {
            auto missing = selected;
            missing.remove(name);
            check(!target.acceptsDetail(200, missing), "missing detail field");
            check(!target.acceptsWrite(200, missing, input), "missing update field");
            if (name == idField) {
                const auto noId = Target::fromSelection(kind, missing);
                check(noId.id < 0 && noId.path().isEmpty() && !noId.acceptsDetail(200, selected), "missing ID became an addition");
            }
        }
        for (const auto& id : QJsonArray{0, -1, 3.25, 999, "11", 2147483648.0, QJsonValue::Null}) {
            auto mismatch = selected;
            mismatch[idField] = id;
            check(!target.acceptsDetail(200, mismatch), "invalid or mismatched detail ID");
            check(!target.acceptsWrite(200, mismatch, input), "invalid or mismatched update ID");
        }
    };
    exercise(Resource::category, category, "bookCategoryId", "/api/book-categories/5");
    exercise(Resource::book, book, "bookId", "/api/books/11");
    exercise(Resource::copy, copy, "copyId", "/api/copies/123");

    const Target existing = Target::fromSelection(Resource::book, book);
    const Target add{Resource::book};
    QJsonObject input{{"title", "明史"}, {"author", "张廷玉"}, {"publisher", QJsonValue::Null},
                      {"isbn", QJsonValue::Null}, {"bookCategoryId", 5}};
    check(existing.acceptsWrite(200, book, input), "valid edit");
    check(!existing.acceptsWrite(201, book, input), "wrong edit status");
    auto changed = book;
    changed["availableCopies"] = 4;
    check(!existing.acceptsDetail(200, changed), "impossible inventory");
    changed["availableCopies"] = 3;
    check(!add.acceptsWrite(201, changed, input), "unexpected initial inventory");
    input["initialCopies"] = QJsonObject{{"quantity", 3}, {"shelfLocation", "C"}};
    check(add.acceptsWrite(201, changed, input), "valid initial copies");
    check(!add.acceptsWrite(200, changed, input), "wrong create status");
    changed["bookId"] = 0;
    check(!add.acceptsWrite(201, changed, input), "missing positive new ID");
    changed = book;
    changed["isbn"] = "invalid";
    check(!existing.acceptsDetail(200, changed), "invalid ISBN text");
    changed = book;
    changed["title"] = "其他";
    check(!existing.acceptsWrite(200, changed, input), "different saved title");
    changed["title"] = false;
    check(!existing.acceptsDetail(200, changed), "wrong title type");

    const auto selectedCopy = Target::fromSelection(Resource::copy, copy);
    changed = copy;
    changed["bookId"] = 99;
    check(!selectedCopy.acceptsDetail(200, changed), "different owning book");
    check(!selectedCopy.acceptsWrite(200, changed, {{"shelfLocation", "C"}}), "different copy parent after save");
    changed = copy;
    changed["isBorrowed"] = 1;
    check(!selectedCopy.acceptsDetail(200, changed), "integer for boolean");
}

void batches() {
    QJsonObject one{{"bookId", 9}, {"copyId", 11}, {"shelfLocation", "甲"}, {"isBorrowed", false}};
    QJsonObject two{{"bookId", 8}, {"copyId", 12}, {"shelfLocation", "乙"}, {"isBorrowed", false}};
    const QJsonArray request{QJsonObject{{"bookId", 9}, {"shelfLocation", "甲"}, {"quantity", 1}},
                             QJsonObject{{"bookId", 8}, {"shelfLocation", "乙"}, {"quantity", 1}}};
    const auto verify = [&request](int status, QJsonArray rows) {
        return validCopyBatch(status, {{"copies", rows}}, request);
    };
    check(verify(201, {one, two}), "valid batch");
    check(!verify(200, {one, two}), "wrong batch status");
    check(!verify(201, {two, one}), "reordered batch");
    check(!verify(201, {one}), "truncated batch");
    check(!verify(201, {one, two, one}), "oversized batch");
    one["copyId"] = 12;
    check(!verify(201, {one, two}), "duplicate copy ID");
    one["copyId"] = 11;
    two["isBorrowed"] = true;
    check(!verify(201, {one, two}), "new copy cannot be occupied");
}
}  // namespace

int main() {
    try {
        details();
        batches();
        std::cout << "PASS REV-05 positive and matching IDs, complete detail, write and batch responses\n";
        return 0;
    } catch (const std::exception& error) {
        std::cerr << "FAILED " << error.what() << '\n';
        return 1;
    }
}
