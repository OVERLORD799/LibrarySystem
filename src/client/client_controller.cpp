#include "client_controller.hpp"
#include <QApplication>

namespace desktop {
namespace {
QString explain(ApiStatus status) {
    switch (status) {
    case ApiStatus::unauthorized: return "账号或密码不正确，或账号不可用。";
    case ApiStatus::invalid: return "登录信息格式有误，请检查后重试。";
    case ApiStatus::forbidden: return "当前账号没有访问权限。";
    case ApiStatus::tooLarge: return "登录信息过长，请重新输入。";
    case ApiStatus::database: return "服务已连接，但数据库暂不可用。请稍后重试。";
    case ApiStatus::offline: return "无法连接本机服务，请启动服务端后重试。";
    case ApiStatus::timeout: return "请求超时，请检查服务状态后重试。";
    case ApiStatus::server: return "服务端暂时无法处理登录，请稍后重试。";
    default: return "服务响应异常，请检查本机服务版本。";
    }
}
}  // namespace

ClientController::ClientController(int port) : network_(port), api_(network_) {
    connect(&business_, &BusinessApi::unauthorized, this, [this] {
        if (session_.user()) { finish("会话已失效，请重新登录。", true); }
    });
    connect(&login_, &LoginWindow::submitted, this, &ClientController::login);
    connect(&login_, &LoginWindow::closing, this, &ClientController::close);
    connect(&heartbeat_, &QTimer::timeout, this, &ClientController::refresh);
    expiry_.setSingleShot(true);
    expiry_.setTimerType(Qt::PreciseTimer);
    connect(&expiry_, &QTimer::timeout, this, &ClientController::checkExpiry);
}
void ClientController::start() { login_.showLogin(); }

void ClientController::login(const QString& name, const QString& password) {
    const auto generation = session_.clear();
    api_.login(name, password, [this, generation](LoginResult result) {
        if (session_.generation() != generation) { return; }
        if (const auto* status = std::get_if<ApiStatus>(&result)) {
            login_.rejectLogin(explain(*status));
            return;
        }
        session_.start(std::get<UserSession>(std::move(result)));
        workspace_ = std::make_unique<WorkspaceWindow>(*session_.user(), business_);
        connect(workspace_.get(), &WorkspaceWindow::logoutRequested, this, &ClientController::logout);
        connect(workspace_.get(), &WorkspaceWindow::checkRequested, this, &ClientController::refresh);
        connect(workspace_.get(), &WorkspaceWindow::closing, this, &ClientController::close);
        workspace_->show();
        login_.hide();
        login_.clearFields();
        heartbeat_.start(15000);
        checkExpiry();
        refresh();
    });
}

void ClientController::checkExpiry() {
    if (!session_.user()) { return; }
    const auto remaining = QDateTime::currentDateTimeUtc().msecsTo(session_.user()->expiresAt);
    if (remaining <= 0) {
        finish("会话已到期，请重新登录。", true);
    } else {
        // 从绝对到期时刻计算，避免休眠唤醒或计时误差导致滑动续期。
        workspace_->setRemaining(remaining);
        expiry_.start(static_cast<int>(qMin<qint64>(remaining, 30000)));
    }
}
void ClientController::refresh() {
    if (!session_.user() || checking_) { return; }
    const auto generation = session_.generation();
    checking_ = true;
    workspace_->checking(true);
    api_.health(session_.user()->bearer, [this, generation](ApiStatus result) {
        if (session_.generation() != generation) { return; }
        checking_ = false;
        if (result == ApiStatus::unauthorized) {
            finish("会话已失效，请重新登录。", true);
            return;
        }
        workspace_->checking(false);
        workspace_->setStatus(result);
    });
}
void ClientController::logout() {
    if (!session_.user()) { return; }
    const auto bearer = session_.user()->bearer;
    finish("本机已退出，正在通知服务端…", false);
    const auto generation = session_.generation();
    api_.logout(bearer, [this, generation](ApiStatus result) {
        // 不让旧注销结果覆盖新登录、错误提示或新用户的工作窗口。
        if (session_.generation() != generation) { return; }
        if (result == ApiStatus::ok) { login_.message("已安全退出登录。", false); }
        else if (result == ApiStatus::unauthorized) {
            login_.message("本机已退出，服务端会话已失效。", false);
        } else {
            login_.message("本机已退出，未能确认服务端注销。", true);
        }
    });
}
void ClientController::finish(const QString& message, bool error) {
    clearSession();
    login_.showLogin(message, error);
    if (auto* previous = workspace_.release()) {
        previous->hide();
        previous->forgetIdentity();
        previous->deleteLater();
    }
}
void ClientController::close() {
    if (closing_) { return; }
    closing_ = true;
    const auto bearer = session_.user() ? session_.user()->bearer : QByteArray{};
    clearSession();
    if (bearer.isEmpty()) { return; }
    // 窗口立即关闭。保留事件循环至异步注销结束，最长 1.5 秒。无同步网络等待。
    QApplication::setQuitOnLastWindowClosed(false);
    const auto current = session_.generation();
    auto quit = [this, current] {
        if (closing_ && current == session_.generation()) { QCoreApplication::quit(); }
    };
    QTimer::singleShot(1500, this, quit);
    api_.logout(bearer, [quit](ApiStatus) { quit(); });
}
void ClientController::clearSession() {
    expiry_.stop();
    heartbeat_.stop();
    session_.clear();
    checking_ = false;
}
}  // namespace desktop
