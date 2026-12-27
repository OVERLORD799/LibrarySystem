#include "login_window.hpp"
#include "artwork.hpp"
#include "ui_login_window.h"
#include <QAction>
#include <QCloseEvent>
#include <QResizeEvent>
#include <QScreen>
#include <QStyle>
#include <QShortcut>

namespace desktop {
LoginWindow::LoginWindow() : ui_(std::make_unique<Ui::LoginWindow>()) {
    ui_->setupUi(this);
    // Windows 先用缩放前的布局最小值处理 WM_GETMINMAXINFO。窗口的最小值由紧凑布局决定。
    ui_->layout->setSizeConstraint(QLayout::SetNoConstraint);
    setWindowIcon(QIcon(brand(48)));
    ui_->mark->setPixmap(brand(46));
    setMinimumSize(740, 390);
    ui_->submit->setCursor(Qt::PointingHandCursor);
    ui_->loginName->addAction(glyph(Icon::user, "#62847b"), QLineEdit::LeadingPosition);
    ui_->passwordEdit->addAction(glyph(Icon::lock, "#62847b"), QLineEdit::LeadingPosition);
    eye_ = ui_->passwordEdit->addAction(QIcon{}, QLineEdit::TrailingPosition);
    eye_->setCheckable(true);
    connect(eye_, &QAction::triggered, this, &LoginWindow::reveal);
    reveal(false);
    setTabOrder(ui_->loginName, ui_->passwordEdit);
    setTabOrder(ui_->passwordEdit, ui_->submit);
    connect(ui_->loginName, &QLineEdit::returnPressed, this, &LoginWindow::submit);
    connect(ui_->passwordEdit, &QLineEdit::returnPressed, this, &LoginWindow::submit);
    connect(ui_->submit, &QPushButton::clicked, this, &LoginWindow::submit);
    for (const auto key : {Qt::Key_Return, Qt::Key_Enter}) {
        auto* submitKey = new QShortcut(QKeySequence(key), ui_->submit);
        submitKey->setContext(Qt::WidgetShortcut);
        connect(submitKey, &QShortcut::activated, this, &LoginWindow::submit);
    }
    connect(ui_->loginName, &QLineEdit::textEdited, this, [this] {
        ui_->passwordEdit->clear();
        reveal(false);
        message({}, false);
    });
    connect(ui_->passwordEdit, &QLineEdit::textEdited, this, [this] { message({}, false); });
    const auto room = screen()->availableGeometry().size() - QSize(36, 64);
    resize(QSize(984, 600).boundedTo(room));
}
LoginWindow::~LoginWindow() = default;

void LoginWindow::resizeEvent(QResizeEvent* event) {
    QWidget::resizeEvent(event);
    const bool compact = height() < 500;
    const int formWidth = width() * 54 / 100;
    const int inset = qMax(qMin(68, formWidth / 9), (formWidth - 370) / 2);
    ui_->formLayout->setContentsMargins(inset, 8, inset, 6);
    ui_->coverLayout->setContentsMargins(0, compact ? 18 : 38, 0, compact ? 6 : 20);
    ui_->loginHeading->setFixedHeight(compact ? 44 : 54);
    ui_->loginHint->setFixedHeight(compact ? 29 : 40);
    ui_->nameLabel->setFixedHeight(compact ? 34 : 48);
    ui_->passwordLabel->setFixedHeight(compact ? 39 : 50);
    ui_->loginName->setFixedHeight(compact ? 42 : 48);
    ui_->passwordEdit->setFixedHeight(compact ? 42 : 48);
    ui_->buttonSpace->setFixedHeight(compact ? 21 : 30);
    ui_->submit->setFixedHeight(compact ? 44 : 49);
    ui_->message->setFixedHeight(51);
}

void LoginWindow::submit() {
    if (!ui_->submit->isEnabled()) { return; }
    const auto name = ui_->loginName->text();
    if (name.trimmed().isEmpty() || name.size() > 64) {
        message("请输入账号，长度不超过 64 个字符。", true);
        ui_->loginName->setFocus();
        ui_->loginName->selectAll();
        return;
    }
    if (ui_->passwordEdit->text().isEmpty()) {
        message("请输入密码。", true);
        ui_->passwordEdit->setFocus();
        return;
    }
    reveal(false);
    setBusy(true);
    message({}, false);
    emit submitted(name, ui_->passwordEdit->text());
    ui_->passwordEdit->clear();
}
void LoginWindow::setBusy(bool busy) {
    ui_->loginName->setEnabled(!busy);
    ui_->passwordEdit->setEnabled(!busy);
    ui_->submit->setEnabled(!busy);
    ui_->submit->setText(busy ? "正在登录…" : "登 录");
}
void LoginWindow::reveal(bool visible) {
    eye_->setChecked(visible);
    eye_->setToolTip(visible ? "隐藏密码" : "显示密码");
    eye_->setIcon(glyph(visible ? Icon::hidden : Icon::eye, "#52766d"));
    ui_->passwordEdit->setEchoMode(visible ? QLineEdit::Normal : QLineEdit::Password);
}
void LoginWindow::message(const QString& text, bool error) {
    ui_->message->setProperty("error", error);
    ui_->message->style()->unpolish(ui_->message);
    ui_->message->style()->polish(ui_->message);
    ui_->message->setText(text);
}
void LoginWindow::rejectLogin(const QString& text) {
    ui_->passwordEdit->clear();
    reveal(false);
    setBusy(false);
    message(text, true);
    ui_->passwordEdit->setFocus();
}
void LoginWindow::clearFields() {
    ui_->loginName->clear();
    ui_->passwordEdit->clear();
    reveal(false);
    message({}, false);
}
void LoginWindow::showLogin(const QString& text, bool error) {
    clearFields();
    setBusy(false);
    message(text, error);
    show();
    ui_->loginName->setFocus();
}
void LoginWindow::closeEvent(QCloseEvent* event) {
    emit closing();
    clearFields();
    QWidget::closeEvent(event);
}
}  // namespace desktop
