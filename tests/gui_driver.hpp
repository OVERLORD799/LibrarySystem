#pragma once
#include <QDir>
#include <QJsonObject>
#include <QLabel>
#include <QLineEdit>
#include <QPushButton>
#include <functional>

namespace ui_test {
void require(bool condition, const char* check);
QWidget* window(const QString& name);
void wait(const std::function<bool()>& ready, const char* name, int ms = 12000);
void click(QWidget* target);
void enter(QLineEdit* field, const QString& text);
QJsonObject privateOptions();
template<class T>
T* child(QWidget* parent, const QString& name) {
    auto* result = parent->findChild<T*>(name);
    require(result, "missing widget");
    return result;
}
class Driver {
    QJsonObject options_ = privateOptions();
    QDir output_{options_.value("output").toString()};
    QString mode_ = options_.value("mode").toString();
    QWidget* login_ = window("LoginWindow");
    QLineEdit* name_ = child<QLineEdit>(login_, "loginName");
    QLineEdit* password_ = child<QLineEdit>(login_, "passwordEdit");
    QPushButton* submit_ = child<QPushButton>(login_, "submit");
    QLabel* message_ = child<QLabel>(login_, "message");

    void log(const QString& text);
    void sync(const QString& event);
    void fit(QWidget* w);
    void capture(QWidget* w, const QString& name);
    void expectMessage(const QString& text);
    void attempt(const QString& name, const QString& key, bool wrong = false);
    QWidget* signIn(const QString& name, const QString& key, bool admin);
    void nav(QWidget* work, bool admin);
    void logout(QWidget* work, bool remote = true);
    void formChecks();
    void business();
    void catalog(QWidget* work);
    void readers(QWidget* work);
    void maintenance(QWidget* work);
    void transitions();
    void compactDialogs(QWidget* work);
    void loans(QWidget* work);
    void dropdowns(QWidget* work);
public:
    int run();
};
}  // namespace ui_test
