#include <QScrollArea>
#ifdef LIBRARY_HAS_BOOKS
#include "books/pages.hpp"
#endif
#ifdef LIBRARY_HAS_READERS
#include "readers/pages.hpp"
#endif
#ifdef LIBRARY_HAS_LOANS
#include "loans/pages.hpp"
#endif
#include "workspace_window.hpp"
#include "artwork.hpp"
#include "ui_workspace_window.h"
#include <QButtonGroup>
#include <QCloseEvent>
#include <QScreen>
#include <QStyle>

namespace desktop {
namespace {
struct Item { const char* title; Icon icon; };
const QList<Item> adminItems{{"首页", Icon::home}, {"图书类别管理", Icon::categories},
    {"图书管理", Icon::books}, {"读者类别管理", Icon::card}, {"读者管理", Icon::people},
    {"借阅记录查询（只读）", Icon::history}};
const QList<Item> readerItems{{"首页", Icon::home}, {"图书查询与借阅", Icon::search},
    {"当前借阅", Icon::borrowed}, {"历史借阅", Icon::history}, {"归还与撤销", Icon::undo}};
}  // namespace

WorkspaceWindow::WorkspaceWindow(const UserSession& user, BusinessApi& api)
    : ui_(std::make_unique<Ui::WorkspaceWindow>()), group_(new QButtonGroup(this)), name_(user.loginName),
      api_(api), admin_(user.role == Role::admin) {
    ui_->setupUi(this);
    // Windows 先用缩放前的布局最小值处理 WM_GETMINMAXINFO。窗口的最小值由紧凑布局决定。
    ui_->shell->setSizeConstraint(QLayout::SetNoConstraint);
    const bool admin = user.role == Role::admin;
    setWindowIcon(QIcon(brand(48)));
    setWindowTitle(admin ? "图书管理系统 · 管理员工作台" : "图书管理系统 · 读者中心");
    setMinimumSize(775, 390);
    ui_->sidebar->setSizePolicy(QSizePolicy::Fixed, QSizePolicy::Ignored);
    ui_->content->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Ignored);
    ui_->sideLayout->setSizeConstraint(QLayout::SetNoConstraint);
    ui_->mark->setPixmap(brand(35));
    ui_->section->setText(admin ? "管理导航" : "图书借阅管理");
    ui_->avatar->setPixmap(glyph(Icon::user, "#286757", 17).pixmap(17, 17));
    ui_->accountName->setTextFormat(Qt::PlainText);
    ui_->avatar->setFixedSize(30, 30);
    ui_->avatar->setAlignment(Qt::AlignCenter);
    ui_->roleTag->setFixedHeight(28);
    ui_->roleTag->setAlignment(Qt::AlignCenter);
    ui_->roleTag->setText(admin ? "系统管理员" : "读者");
    ui_->welcomeTitle->setText(admin ? "管理员工作台" : "读者中心");
    ui_->welcomeHint->setText(admin ? "维护书目与读者资料，查询借阅记录。"
                                    : "查找想读的书，查看借期并办理归还。");
    ui_->desk->setDesk();
    ui_->expiresAt->setText(user.expiresAt.toLocalTime().toString("MM 月 dd 日  HH:mm"));
    ui_->dbIcon->setPixmap(glyph(Icon::database, "#22735f", 22).pixmap(22));
    ui_->clockIcon->setPixmap(glyph(Icon::clock, "#996023", 22).pixmap(22));
    ui_->refresh->setIcon(glyph(Icon::refresh, "#186753", 16));
    ui_->refresh->setToolTip("检查会话、服务端与数据库连接");
    ui_->logout->setIcon(glyph(Icon::logout, "#e4f3ed"));
    ui_->logout->setIconSize({19, 19});

    // 只为服务端确认的角色创建入口。切换账户时整个工作窗口会被销毁。
    const auto& items = admin ? adminItems : readerItems;
    for (int i = 0; i < items.size(); ++i) {
        auto* button = new QPushButton(QString::fromUtf8(items[i].title), ui_->sidebar);
        button->setObjectName("nav" + QString::number(i));
        button->setProperty("nav", true);
        button->setCheckable(true);
        button->setIcon(glyph(items[i].icon, "#d9f1e7"));
        button->setIconSize({19, 19});
        group_->addButton(button, i);
        ui_->navigation->addWidget(button);
    }
    connect(group_, &QButtonGroup::idClicked, this, &WorkspaceWindow::navigate);
    connect(ui_->logout, &QPushButton::clicked, this, &WorkspaceWindow::logoutRequested);
    connect(ui_->refresh, &QPushButton::clicked, this, &WorkspaceWindow::checkRequested);
    for (auto* button : findChildren<QPushButton*>()) { button->setCursor(Qt::PointingHandCursor); }
    navigate(0);
    group_->button(0)->setFocus();
    const auto room = screen()->availableGeometry().size() - QSize(36, 64);
    resize(QSize(1240, 740).boundedTo(room));
}
WorkspaceWindow::~WorkspaceWindow() = default;

void WorkspaceWindow::navigate(int id) {
    auto* button = group_->button(id);
    if (!button) { return; }
    button->setChecked(true);
    ui_->pageTitle->setText(button->text());
    if (module_) {
        ui_->pages->removeWidget(module_);
        module_->hide();
        module_->deleteLater();
        module_ = nullptr;
    }
    if (id == 0) { ui_->pages->setCurrentWidget(ui_->home); return; }

    // 重进页面时重新读取类别、库存与状态。旧页随父控件释放，异步回调由 QPointer 隔离。
    auto* scroll = new QScrollArea(ui_->pages);
    scroll->setObjectName("businessArea");
    scroll->setFrameShape(QFrame::NoFrame);
    scroll->setWidgetResizable(true);
    QWidget* page = nullptr;
#ifdef LIBRARY_HAS_BOOKS
    if (admin_ && (id == 1 || id == 2)) { page = books::createPage(api_, id, scroll); }
#endif
#ifdef LIBRARY_HAS_READERS
    if (admin_ && (id == 3 || id == 4)) { page = readers::createPage(api_, id, scroll); }
#endif
#ifdef LIBRARY_HAS_LOANS
    if (!admin_ || id == 5) { page = loans::createPage(api_, id, scroll); }
#endif
    if (!page) { // 单模块开发构建没有装配其他子目录。
        page = new QLabel("当前构建未包含此模块。", scroll);
    }
    scroll->setWidget(page);
    module_ = scroll;
    ui_->pages->addWidget(scroll);
    ui_->pages->setCurrentWidget(scroll);
}
void WorkspaceWindow::checking(bool busy) {
    ui_->refresh->setEnabled(!busy);
    ui_->refresh->setText(busy ? "检查中" : "刷新");
}
void WorkspaceWindow::setStatus(ApiStatus status) {
    const bool ok = status == ApiStatus::ok;
    const bool down = status == ApiStatus::database;
    ui_->connectionState->setProperty("error", !ok);
    ui_->connectionState->style()->unpolish(ui_->connectionState);
    ui_->connectionState->style()->polish(ui_->connectionState);
    ui_->connectionState->setText(ok ? "连接正常" : down ? "数据库不可用" :
        status == ApiStatus::offline ? "服务已离线" :
        status == ApiStatus::timeout ? "连接超时" : "服务异常");
    ui_->lastChecked->setText("上次检查  " + QTime::currentTime().toString("HH:mm:ss"));
    ui_->connectionHint->setText(ok ? "本机服务与数据库均可用" : down ? "服务在线，请检查数据库" :
        "检查本机服务后点击刷新");
}
void WorkspaceWindow::setRemaining(qint64 milliseconds) {
    const auto minutes = milliseconds / 60000;
    ui_->remaining->setText(minutes ? QString("剩余 %1 分钟").arg(minutes) : "剩余不足 1 分钟");
}
void WorkspaceWindow::resizeEvent(QResizeEvent* event) {
    QWidget::resizeEvent(event);
    const bool small = height() < 540 || width() < 940;
    const int margin = small ? 15 : qMin(44, width() / 32);
    const bool wide = width() > 1350 && height() > 720;
    ui_->lastChecked->setVisible(!small);
    ui_->remaining->setVisible(!small);
    ui_->welcomeTitle->setStyleSheet(wide ? "font-size: 36px;" : "");
    ui_->welcomeHint->setStyleSheet(wide ? "font-size: 17px;" : "");
    ui_->sidebar->setFixedWidth(small ? 212 : 242);
    ui_->sideLayout->setContentsMargins(small ? 9 : 15, small ? 12 : 27, small ? 9 : 15, small ? 10 : 19);
    ui_->section->setFixedHeight(small ? 36 : 63);
    ui_->navigation->setSpacing(small ? 2 : 6);
    for (auto* button : group_->buttons()) { button->setFixedHeight(small ? 36 : 46); }
    ui_->logout->setFixedHeight(small ? 38 : 44);
    ui_->topbar->setFixedHeight(small ? 54 : 74);
    ui_->titleRow->setContentsMargins(margin, 0, margin, 0);
    const int inset = qMax(margin, (width() - ui_->sidebar->width() - 1210) / 2);
    const int vertical = qMax(margin, (height() - 750) / 2);
    ui_->homeLayout->setContentsMargins(inset, vertical, inset, vertical);
    ui_->homeLayout->setSpacing(small ? 8 : 19);
    ui_->cards->setSpacing(small ? 12 : 22);
    ui_->welcomeLayout->setContentsMargins(small ? 18 : 35, 8, 10, 8);
    for (auto* layout : {ui_->timeLayout, ui_->healthLayout}) {
        layout->setContentsMargins(small ? 12 : 24, small ? 8 : 19, small ? 12 : 24, small ? 9 : 22);
        layout->setSpacing(small ? 3 : 7);
        layout->setStretch(1, 1);
        layout->setStretch(3, wide ? 1 : 0);
    }
    const int room = qBound(86, width() / 5, 330);
    ui_->accountName->setText(ui_->accountName->fontMetrics().elidedText(name_, Qt::ElideMiddle, room));
    ui_->accountName->setToolTip(name_.toHtmlEscaped());
}
void WorkspaceWindow::forgetIdentity() {
    name_.clear();
    ui_->accountName->clear();
    ui_->accountName->setToolTip({});
    ui_->roleTag->clear();
    ui_->expiresAt->clear();
    ui_->lastChecked->clear();
    ui_->remaining->clear();
}
void WorkspaceWindow::closeEvent(QCloseEvent* event) {
    emit closing();
    forgetIdentity();
    QWidget::closeEvent(event);
}
}  // namespace desktop
