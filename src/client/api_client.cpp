#include "api_client.hpp"
#include <QNetworkProxy>
#include <QNetworkReply>
#include <QTimer>

namespace desktop {
namespace {
constexpr int requestTimeoutMs = 8000;
}
ApiClient::ApiClient(int port) : origin_(QString("http://127.0.0.1:%1").arg(port)) {
    network_.setProxy(QNetworkProxy::NoProxy);
}
QNetworkRequest ApiClient::request(const QString& path, const QByteArray& bearer) const {
    QNetworkRequest result{QUrl(origin_ + path)};
    result.setAttribute(QNetworkRequest::RedirectPolicyAttribute, QNetworkRequest::ManualRedirectPolicy);
    result.setAttribute(QNetworkRequest::CacheSaveControlAttribute, false);
    result.setAttribute(QNetworkRequest::CookieSaveControlAttribute, QNetworkRequest::Manual);
    result.setAttribute(QNetworkRequest::CookieLoadControlAttribute, QNetworkRequest::Manual);
    result.setRawHeader("User-Agent", "LibraryClient/0.4");
    result.setRawHeader("Accept", "application/json");
    if (!bearer.isEmpty()) { result.setRawHeader("Authorization", "Bearer " + bearer); }
    result.setTransferTimeout(requestTimeoutMs);
    return result;
}
void ApiClient::send(const QByteArray& method, const QString& path, const QByteArray& body,
                     const QByteArray& bearer, Callback done) {
    auto req = request(path, bearer);
    if (!body.isEmpty()) { req.setHeader(QNetworkRequest::ContentTypeHeader, "application/json; charset=utf-8"); }
    if (method == "GET") { track(network_.get(req), std::move(done)); }
    else if (method == "POST") { track(network_.post(req, body), std::move(done)); }
    else if (method == "PUT") { track(network_.put(req, body), std::move(done)); }
    else if (method == "DELETE") { track(network_.deleteResource(req), std::move(done)); }
    else { done({0, {}, false, false}); }
}
void ApiClient::get(const QString& path, const QByteArray& bearer, Callback done) {
    send("GET", path, {}, bearer, std::move(done));
}
void ApiClient::post(const QString& path, const QByteArray& body, const QByteArray& bearer, Callback done) {
    send("POST", path, body, bearer, std::move(done));
}
void ApiClient::track(QNetworkReply* reply, Callback done) {
    // 传输超时只限制空闲时间，另设总期限，覆盖一直缓慢返回的服务端。
    QTimer::singleShot(requestTimeoutMs, reply, [reply] {
        if (reply->isRunning()) {
            reply->setProperty("deadline", true);
            reply->abort();
        }
    });
    connect(reply, &QNetworkReply::finished, this, [reply, done = std::move(done)] {
        reply->deleteLater();
        const bool timeout = reply->property("deadline").toBool() ||
                             reply->error() == QNetworkReply::TimeoutError;
        const auto status = reply->attribute(QNetworkRequest::HttpStatusCodeAttribute).toInt();
        const auto data = reply->isOpen() ? reply->readAll() : QByteArray{};
        const auto media = reply->rawHeader("Content-Type").split(';').first().trimmed().toLower();
        // Qt 将 4xx、5xx 也记为网络错误，保留这些响应的 JSON 供上层区分失败原因。
        const bool complete = status >= 400 || reply->error() == QNetworkReply::NoError;
        done({status, data, timeout, complete && media == "application/json"});
    });
}
}  // namespace desktop
