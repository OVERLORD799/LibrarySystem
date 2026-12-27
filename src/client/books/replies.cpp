#include "books/replies.hpp"
#include <QRegularExpression>
#include <QSet>

namespace desktop::books {
namespace {
bool text(const QJsonValue& value, int max) {
    const auto string = value.toString();
    return !string.trimmed().isEmpty() && string.size() <= max && !string.contains(QChar::Null);
}

bool isbn(const QJsonValue& value) {
    static const QRegularExpression format(R"(\A(?:[0-9]{13}|[0-9]{9}[0-9X])\z)");
    return value.isNull() || format.match(value.toString()).hasMatch();
}
}  // namespace

bool validRecord(Resource resource, const QJsonObject& row) {
    switch (resource) {
    case Resource::category:
        return row.size() == 2 && row["bookCategoryId"].toInt() > 0 && text(row["categoryName"], 60);
    case Resource::book: {
        const int total = row["totalCopies"].toInt(-1);
        const int available = row["availableCopies"].toInt(-1);
        return row.size() == 9 && row["bookId"].toInt() > 0 && row["bookCategoryId"].toInt() > 0 &&
               text(row["title"], 200) && text(row["author"], 120) && text(row["categoryName"], 60) &&
               (row["publisher"].isNull() || text(row["publisher"], 120)) && isbn(row["isbn"]) &&
               available >= 0 && total >= available;
    }
    case Resource::copy:
        return row.size() == 4 && row["copyId"].toInt() > 0 && row["bookId"].toInt() > 0 &&
               text(row["shelfLocation"], 80) && row["isBorrowed"].isBool();
    }
    return false;
}

Target Target::fromSelection(Resource kind, const QJsonObject& row) {
    const auto key = kind == Resource::category ? "bookCategoryId" : kind == Resource::book ? "bookId" : "copyId";
    const int selected = row[key].toInt();
    return {kind, selected > 0 ? selected : -1, kind == Resource::copy ? row["bookId"].toInt() : 0};
}

QString Target::path() const {
    if (id < 0) { return {}; }
    const QString base = resource == Resource::category ? "/api/book-categories" :
                         resource == Resource::book ? "/api/books" : "/api/copies";
    return id > 0 ? base + "/" + QString::number(id) : base;
}

bool Target::acceptsDetail(int status, const QJsonObject& row) const {
    if (status != 200 || id <= 0 || !validRecord(resource, row)) { return false; }
    const auto returned = fromSelection(resource, row);
    return returned.id == id && returned.parentBookId == parentBookId;
}

bool Target::acceptsWrite(int status, const QJsonObject& row, const QJsonObject& input) const {
    if (id == 0) {
        if (status != 201 || resource == Resource::copy || !validRecord(resource, row)) { return false; }
        if (resource == Resource::book) {
            const auto count = input["initialCopies"].toObject()["quantity"].toInt();
            if (row["totalCopies"].toInt() != count || row["availableCopies"].toInt() != count) { return false; }
        }
    } else if (!acceptsDetail(status, row)) {
        return false;
    }
    // 可编辑字段应与实际提交内容相同。库存、类别名称等关联列由服务端计算。
    for (auto it = input.constBegin(); it != input.constEnd(); ++it) {
        if (it.key() != "initialCopies" && row[it.key()] != it.value()) { return false; }
    }
    return !input.isEmpty();
}

bool validCopyBatch(int status, const QJsonObject& response, const QJsonArray& inputs) {
    const auto copies = response["copies"].toArray();
    if (status != 201 || response.size() != 1 || copies.isEmpty() || copies.size() > 1000) { return false; }
    QSet<int> ids;
    int index = 0;
    for (const auto& value : inputs) {
        const auto input = value.toObject();
        const int count = input["quantity"].toInt();
        if (count <= 0 || count > copies.size() - index) { return false; }
        for (int i = 0; i < count; ++i) {
            const auto row = copies.at(index++).toObject();
            if (!validRecord(Resource::copy, row) || row["isBorrowed"].toBool() ||
                row["bookId"] != input["bookId"] || row["shelfLocation"] != input["shelfLocation"]) {
                return false;
            }
            ids.insert(row["copyId"].toInt());
        }
    }
    return index == copies.size() && ids.size() == copies.size();
}
}  // namespace desktop::books
