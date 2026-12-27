#pragma once
#include "api_client.hpp"
#include "session_context.hpp"
#include <QJsonArray>
#include <QJsonObject>
#include <QMap>
#include <QPointer>

namespace desktop {
using Query = QMap<QString, QString>;
struct BusinessResult {
    int status = 0;
    QJsonObject data;
    QString code, message;
    bool ok() const { return code.isEmpty() && (status == 200 || status == 201); }
};

class BusinessApi final : public QObject {
    Q_OBJECT
public:
    using Callback = std::function<void(BusinessResult)>;
    BusinessApi(ApiClient& client, const SessionContext& session) : client_(client), session_(session) {}
    void get(QObject* owner, const QString& path, const Query& query, Callback);
    void post(QObject* owner, const QString& path, const QJsonObject& body, Callback);
    void put(QObject* owner, const QString& path, const QJsonObject& body, Callback);
    void remove(QObject* owner, const QString& path, Callback);
    // 类别选项逐页异步收集。成功后 data["items"] 是所有记录，失败不暴露半份列表。
    void loadAll(QObject* owner, const QString& path, Callback);
signals:
    void unauthorized();
private:
    void send(QObject*, const QByteArray& method, const QString& path, const QJsonObject&, Callback);
    void loadPage(QObject*, const QString& path, int page, int expectedTotal, QJsonArray items, Callback);
    ApiClient& client_;
    const SessionContext& session_;
};
}  // namespace desktop
