#pragma once
#include "business_api.hpp"

namespace desktop::loans {
enum class View { catalog = 1, current, history, closing, admin };
enum class Action { inspectBook, inspectLoan, borrow, returnBook, cancel };

// 目录只读路径与管理员书目维护共用。身份由 BusinessApi 从当前会话取得。
class LoanApi {
public:
    LoanApi(BusinessApi& api, View view) : api_(api), view_(view) {}
    using Callback = BusinessApi::Callback;
    void list(QObject* owner, Query, Callback);
    void detail(QObject* owner, int id, Callback);
    void submit(QObject* owner, Action action, int id, Callback);
    void choices(QObject* owner, Callback);
    void readers(QObject* owner, Callback);
private:
    QString path() const;
    BusinessApi& api_;
    View view_;
};
}  // namespace desktop::loans
