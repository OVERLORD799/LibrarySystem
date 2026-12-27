#include "loans/loan_api.hpp"
#include <QDateTime>
#include <utility>

namespace desktop::loans {
namespace {
bool validStamp(const QJsonValue& value) {
    const auto text = value.toString();
    return text.endsWith('Z') && QDateTime::fromString(text, Qt::ISODateWithMs).isValid();
}

bool validRecord(const QJsonObject& data, bool book) {
    if (data.value("bookId").toInt() <= 0 || data.value("title").toString().isEmpty()) { return false; }
    if (book) {
        const int available = data.value("availableCopies").toInt(-1);
        return !data.value("categoryName").toString().isEmpty() && !data.value("author").toString().isEmpty() &&
               available >= 0 && data.value("totalCopies").toInt(-1) >= available;
    }
    const auto state = data.value("status").toString();
    const auto returned = data.value("returnedAt");
    const auto cancelled = data.value("cancelledAt");
    const bool validState = (state == "BORROWED" && returned.isNull() && cancelled.isNull()) ||
                            (state == "RETURNED" && validStamp(returned) && cancelled.isNull()) ||
                            (state == "CANCELLED" && validStamp(cancelled) && returned.isNull());
    return validState && data.value("isOverdue").isBool() && data.value("loanId").toInt() > 0 &&
           data.value("copyId").toInt() > 0 && validStamp(data.value("borrowedAt")) &&
           validStamp(data.value("dueAt")) && data.value("borrowPeriodDaysSnapshot").toInt() > 0 &&
           !data.value("bookCategoryName").toString().isEmpty() &&
           !data.value("readerCategorySnapshot").toString().isEmpty() &&
           !data.value("currentReaderCategoryName").toString().isEmpty() &&
           !data.value("readerNumber").toString().isEmpty() && !data.value("displayName").toString().isEmpty();
}

BusinessResult invalidReply(bool write = false) {
    return {0, {}, "PROTOCOL", write ? "提交结果未确认，请先查询借阅历史，避免重复操作。" : "数据格式异常，请刷新后重试。"};
}
}  // namespace

QString LoanApi::path() const {
    if (view_ == View::catalog) { return "/api/books"; }
    return view_ == View::admin ? "/api/admin/loans" : "/api/loans";
}

void LoanApi::list(QObject* owner, Query query, Callback done) {
    if (view_ == View::current || view_ == View::closing) { query.insert("status", "BORROWED"); }
    if (view_ == View::history) { query.insert("includeCancelled", "true"); }
    api_.get(owner, path(), query, [book = view_ == View::catalog, done = std::move(done)](BusinessResult result) {
        if (result.ok()) {
            for (const auto& item : result.data.value("items").toArray()) {
                if (!validRecord(item.toObject(), book)) { return done(invalidReply()); }
            }
        }
        done(std::move(result));
    });
}

void LoanApi::detail(QObject* owner, int id, Callback done) {
    api_.get(owner, path() + "/" + QString::number(id), {},
        [book = view_ == View::catalog, id, done = std::move(done)](BusinessResult result) {
            if (result.ok() && (!validRecord(result.data, book) ||
                result.data.value(book ? "bookId" : "loanId").toInt() != id)) { return done(invalidReply()); }
            done(std::move(result));
        });
}

void LoanApi::submit(QObject* owner, Action action, int id, Callback done) {
    const bool borrow = action == Action::borrow;
    const bool cancel = action == Action::cancel;
    const bool allowed = (borrow && view_ == View::catalog) ||
        ((cancel || action == Action::returnBook) && (view_ == View::current || view_ == View::closing));
    if (!allowed || id <= 0) { return done({0, {}, "INVALID_ARGUMENT", "请选择可操作的记录。"}); }
    auto check = [id, borrow, cancel, done = std::move(done)](BusinessResult result) {
        if (result.ok() && (result.status != (borrow ? 201 : 200) || !validRecord(result.data, false) ||
            result.data.value(borrow ? "bookId" : "loanId").toInt() != id ||
            result.data.value("status").toString() != (borrow ? "BORROWED" : cancel ? "CANCELLED" : "RETURNED"))) {
            return done(invalidReply(true));
        }
        done(std::move(result));
    };
    if (borrow) { return api_.post(owner, "/api/loans", {{"bookId", id}}, std::move(check)); }
    const auto url = "/api/loans/" + QString::number(id);
    if (cancel) { return api_.remove(owner, url, std::move(check)); }
    api_.post(owner, url + "/return", {}, std::move(check));
}

void LoanApi::choices(QObject* owner, Callback done) {
    api_.loadAll(owner, view_ == View::catalog ? "/api/book-categories" : "/api/books", std::move(done));
}
void LoanApi::readers(QObject* owner, Callback done) {
    if (view_ != View::admin) { return done({0, {}, "FORBIDDEN", "无法读取读者资料。"}); }
    api_.loadAll(owner, "/api/readers", std::move(done));
}
}  // namespace desktop::loans
