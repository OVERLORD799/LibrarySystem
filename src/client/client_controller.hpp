#pragma once
#include "auth_api.hpp"
#include "business_api.hpp"
#include "login_window.hpp"
#include "workspace_window.hpp"
#include <QTimer>

namespace desktop {
class ClientController final : public QObject {
public:
    explicit ClientController(int port);
    void start();
private:
    void login(const QString& name, const QString& password);
    void logout();
    void refresh();
    void finish(const QString& message, bool error);
    void clearSession();
    void close();
    void checkExpiry();

    ApiClient network_;
    AuthApi api_;
    SessionContext session_;
    BusinessApi business_{network_, session_};
    LoginWindow login_;
    std::unique_ptr<WorkspaceWindow> workspace_;
    QTimer expiry_, heartbeat_;
    bool checking_ = false;
    bool closing_ = false;
};
}  // namespace desktop
