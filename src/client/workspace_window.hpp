#pragma once
#include "auth_api.hpp"
#include "business_api.hpp"
#include <QWidget>
#include <memory>

class QButtonGroup;
namespace Ui { class WorkspaceWindow; }
namespace desktop {
class WorkspaceWindow final : public QWidget {
    Q_OBJECT
public:
    WorkspaceWindow(const UserSession&, BusinessApi&);
    ~WorkspaceWindow() override;
    QSize minimumSizeHint() const override { return {775, 390}; }
    bool hasHeightForWidth() const override { return false; }
    void checking(bool);
    void setStatus(ApiStatus);
    void setRemaining(qint64 milliseconds);
    void forgetIdentity();
signals:
    void logoutRequested();
    void checkRequested();
    void closing();
protected:
    void resizeEvent(QResizeEvent*) override;
    void closeEvent(QCloseEvent*) override;
private:
    void navigate(int id);
    std::unique_ptr<Ui::WorkspaceWindow> ui_;
    QButtonGroup* group_;
    QString name_;
    BusinessApi& api_;
    bool admin_;
    QWidget* module_ = nullptr;
};
}  // namespace desktop
