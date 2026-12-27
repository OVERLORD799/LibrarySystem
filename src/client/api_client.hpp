#pragma once
#include <QNetworkAccessManager>
#include <functional>

namespace desktop {
struct HttpResult {
    int status;
    QByteArray body;
    bool timedOut;
    bool jsonResponse;
};

class ApiClient final : public QObject {
public:
    using Callback = std::function<void(HttpResult)>;
    explicit ApiClient(int port);
    void send(const QByteArray& method, const QString& path, const QByteArray& body,
              const QByteArray& bearer, Callback);
    void get(const QString& path, const QByteArray& bearer, Callback);
    void post(const QString& path, const QByteArray& body, const QByteArray& bearer, Callback);
private:
    QNetworkRequest request(const QString& path, const QByteArray& bearer) const;
    void track(QNetworkReply*, Callback);
    QNetworkAccessManager network_;
    QString origin_;
};
}  // namespace desktop
