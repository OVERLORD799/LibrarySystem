#include "business_api.hpp"
#include <QDateTime>
#include <QJsonDocument>
#include <QTimer>
#include <QUrl>

namespace desktop {
namespace {
BusinessResult problem(const QString& code, const QString& message, int status = 0) {
    return {status, {}, code, message};
}
BusinessResult decode(const HttpResult& reply, bool write) {
    const QString advice = write ? "请先核对最新记录，避免重复提交。" : "请稍后重试。";
    if (reply.timedOut) { return problem("TIMEOUT", "请求超时。" + advice); }
    if (!reply.status) { return problem("OFFLINE", "本机服务未连接。" + advice); }
    const auto doc = QJsonDocument::fromJson(reply.body);
    const auto body = doc.object();
    if (reply.jsonResponse && doc.isObject()) {
        if ((reply.status == 200 || reply.status == 201) && !body.isEmpty() && !body.contains("error")) {
            return {reply.status, body, {}, {}};
        }
        const auto error = body.value("error").toObject();
        const auto code = error.value("code").toString();
        const auto message = error.value("message").toString();
        if (reply.status >= 400 && !code.isEmpty() && !message.isEmpty()) {
            return {reply.status, body, code, message};
        }
    }
    return problem("PROTOCOL", "服务响应格式异常。" + advice, reply.status);
}
QString encodedPath(const QString& path, const Query& query) {
    QStringList parts;
    for (auto it = query.cbegin(); it != query.cend(); ++it) {
        parts << QString::fromLatin1(QUrl::toPercentEncoding(it.key()) + "=" + QUrl::toPercentEncoding(it.value()));
    }
    return parts.isEmpty() ? path : path + "?" + parts.join('&');
}
}  // namespace

void BusinessApi::send(QObject* owner, const QByteArray& method, const QString& path,
                       const QJsonObject& input, Callback done) {
    if (!owner || !session_.user()) { return; }
    const auto generation = session_.generation();
    const QPointer<QObject> guard(owner);
    if (session_.user()->expiresAt <= QDateTime::currentDateTimeUtc()) {
        QTimer::singleShot(0, this, [this, generation] {
            if (session_.generation() == generation) { emit unauthorized(); }
        });
        return;
    }
    // 无正文动作（归还、删除）不发送空 JSON 对象。
    auto bytes = input.isEmpty() ? QByteArray{} : QJsonDocument(input).toJson(QJsonDocument::Compact);
    const auto limit = method == "POST" && path == "/api/copies/batch" ? 655360 : 16384;
    if (bytes.size() > limit) {
        QTimer::singleShot(0, owner, [this, generation, done = std::move(done)] {
            if (session_.generation() == generation) {
                done(problem("PAYLOAD_TOO_LARGE", "提交内容过长，请检查数据。", 413));
            }
        });
        return;
    }
    client_.send(method, path, bytes, session_.user()->bearer,
        [this, guard, generation, write = method != "GET", done = std::move(done)](HttpResult reply) {
            if (session_.generation() != generation) { return; }
            if (reply.status == 401) { emit unauthorized(); return; }
            if (guard) { done(decode(reply, write)); }
        });
    bytes.fill('\0');
}
void BusinessApi::get(QObject* owner, const QString& path, const Query& query, Callback done) {
    send(owner, "GET", encodedPath(path, query), {}, std::move(done));
}
void BusinessApi::post(QObject* owner, const QString& path, const QJsonObject& body, Callback done) {
    send(owner, "POST", path, body, std::move(done));
}
void BusinessApi::put(QObject* owner, const QString& path, const QJsonObject& body, Callback done) {
    send(owner, "PUT", path, body, std::move(done));
}
void BusinessApi::remove(QObject* owner, const QString& path, Callback done) {
    send(owner, "DELETE", path, {}, std::move(done));
}
void BusinessApi::loadAll(QObject* owner, const QString& path, Callback done) {
    loadPage(owner, path, 1, -1, {}, std::move(done));
}
void BusinessApi::loadPage(QObject* owner, const QString& path, int page, int expectedTotal,
                           QJsonArray items, Callback done) {
    get(owner, path, {{"page", QString::number(page)}, {"pageSize", "100"}},
        [this, owner, path, page, expectedTotal, items = std::move(items), done = std::move(done)](BusinessResult result) mutable {
            if (!result.ok()) { done(std::move(result)); return; }
            const auto& data = result.data;
            const auto total = data.value("total").toInt(-1);
            const auto batch = data.value("items").toArray();
            if (data.value("page").toInt() != page || data.value("pageSize").toInt() != 100 ||
                !data.value("items").isArray() || total < items.size() ||
                (expectedTotal != -1 && expectedTotal != total) ||
                batch.size() != qMin<qsizetype>(100, total - items.size())) {
                done(problem("PROTOCOL", "列表已变化或分页异常，请刷新。"));
                return;
            }
            // 四个选项接口均按不可变的正整数主键升序返回。拒绝重复、乱序或变更总数的混合页。
            const QString id = path == "/api/book-categories" ? "bookCategoryId" :
                               path == "/api/reader-categories" ? "readerCategoryId" :
                               path == "/api/books" ? "bookId" : path == "/api/readers" ? "readerId" : "";
            int previous = items.isEmpty() ? 0 : items.last().toObject().value(id).toInt();
            for (const auto& item : batch) {
                const int current = item.toObject().value(id).toInt();
                if (current <= previous) {
                    done(problem("PROTOCOL", "选项顺序已变化，请刷新后重试。"));
                    return;
                }
                items.append(item);
                previous = current;
            }
            if (items.size() < total) { loadPage(owner, path, page + 1, total, std::move(items), std::move(done)); }
            else {
                result.data.insert("items", items);
                done(std::move(result));
            }
        });
}
}  // namespace desktop
