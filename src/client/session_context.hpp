#pragma once
#include <QDateTime>
#include <QString>
#include <optional>

namespace desktop {
enum class Role { admin, reader };
struct UserSession {
    QString loginName;
    int accountId;
    Role role;
    std::optional<int> readerId;
    QByteArray bearer;
    QDateTime expiresAt;
};

class SessionContext {
public:
    ~SessionContext() { clear(); }
    quint64 clear() {
        if (user_) { user_->bearer.fill('\0'); }
        user_.reset();
        return ++generation_;
    }
    void start(UserSession user) {
        clear();
        user_ = std::move(user);
    }
    const UserSession* user() const { return user_ ? &*user_ : nullptr; }
    quint64 generation() const { return generation_; }
private:
    // 每次切换身份递增。网络回调只能操作签发请求时的那一代界面。
    quint64 generation_ = 0;
    std::optional<UserSession> user_;
};
}  // namespace desktop
