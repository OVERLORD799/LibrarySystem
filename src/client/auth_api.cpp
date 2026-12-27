#include "auth_api.hpp"
#include <QJsonDocument>
#include <QJsonObject>
#include <QRegularExpression>

namespace desktop {
namespace {
ApiStatus classify(const HttpResult& reply, const QJsonObject& json) {
    if (reply.timedOut) { return ApiStatus::timeout; }
    if (!reply.status) { return ApiStatus::offline; }
    if (!reply.jsonResponse) { return ApiStatus::protocol; }
    const auto code = json.value("error").toObject().value("code").toString();
    if (reply.status == 200) { return ApiStatus::ok; }
    if (reply.status == 401) { return ApiStatus::unauthorized; }
    if (reply.status == 403) { return ApiStatus::forbidden; }
    if (reply.status == 503 && code == "DB_UNAVAILABLE") { return ApiStatus::database; }
    if (reply.status == 413) { return ApiStatus::tooLarge; }
    if (reply.status == 400) { return ApiStatus::invalid; }
    if (reply.status >= 500) { return ApiStatus::server; }
    return ApiStatus::protocol;
}
LoginResult decodeSession(const QJsonObject& json, const QString& name) {
    const auto expires = QDateTime::fromString(json.value("expiresAt").toString(), Qt::ISODateWithMs);
    const auto key = json.value("accessToken").toString();
    const int id = json.value("accountId").toInt();
    const auto role = json.value("role").toString();
    const auto reader = json.value("readerId");
    static const QRegularExpression tokenFormat("^[a-zA-Z0-9_-]{43}$");
    if (json.size() != 6 || json.value("tokenType") != "Bearer" || id <= 0 ||
        key.size() != 43 || !tokenFormat.match(key).hasMatch() || !expires.isValid() ||
        expires.timeSpec() != Qt::UTC ||
        !((role == "ADMIN" && reader.isNull()) || (role == "READER" && reader.toInt() > 0))) {
        return ApiStatus::protocol;
    }
    return UserSession{name, id, role == "ADMIN" ? Role::admin : Role::reader,
                       reader.isNull() ? std::nullopt : std::optional<int>{reader.toInt()},
                       key.toLatin1(), expires};
}
}  // namespace

void AuthApi::login(const QString& name, const QString& password, std::function<void(LoginResult)> done) {
    const QJsonObject input{{"loginName", name}, {"password", password}};
    auto body = QJsonDocument(input).toJson(QJsonDocument::Compact);
    if (body.size() > 16384) { done(ApiStatus::tooLarge); return; }
    client_.post("/api/auth/login", body, {}, [name, done = std::move(done)](HttpResult reply) {
        const auto json = QJsonDocument::fromJson(reply.body).object();
        const auto status = classify(reply, json);
        if (status != ApiStatus::ok) { done(status); return; }
        done(decodeSession(json, name));
    });
    body.fill('\0');
}
void AuthApi::logout(const QByteArray& bearer, Completed done) {
    client_.post("/api/auth/logout", {}, bearer, [done = std::move(done)](HttpResult reply) {
        const auto json = QJsonDocument::fromJson(reply.body).object();
        auto status = classify(reply, json);
        if (status == ApiStatus::ok && !json.value("ok").toBool()) { status = ApiStatus::protocol; }
        done(status);
    });
}
void AuthApi::health(const QByteArray& bearer, Completed done) {
    client_.get("/api/health", bearer, [done = std::move(done)](HttpResult reply) {
        const auto json = QJsonDocument::fromJson(reply.body).object();
        auto status = classify(reply, json);
        if (status == ApiStatus::ok && (json.value("status") != "ok" || json.value("database") != "up")) {
            status = ApiStatus::protocol;
        }
        done(status);
    });
}
}  // namespace desktop
