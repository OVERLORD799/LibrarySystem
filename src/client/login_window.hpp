#pragma once
#include <QWidget>
#include <memory>

namespace Ui { class LoginWindow; }
namespace desktop {
class LoginWindow final : public QWidget {
    Q_OBJECT
public:
    LoginWindow();
    ~LoginWindow() override;
    void showLogin(const QString& text = {}, bool error = false);
    void clearFields();
    void rejectLogin(const QString& text);
    void message(const QString& text, bool error);
signals:
    void submitted(const QString& loginName, const QString& password);
    void closing();
protected:
    void resizeEvent(QResizeEvent*) override;
    void closeEvent(QCloseEvent*) override;
private:
    void submit();
    void setBusy(bool);
    void reveal(bool);
    std::unique_ptr<Ui::LoginWindow> ui_;
    QAction* eye_{};
};
}  // namespace desktop
