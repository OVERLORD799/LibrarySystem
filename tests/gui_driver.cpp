// 单独构建的 Qt Test 驱动。只有通过控件和 HTTP 才能建立身份，测试不修改控制器状态。
#include "gui_driver.hpp"
#include <QApplication>
#include <QAction>
#include <QDir>
#include <QElapsedTimer>
#include <QScrollArea>
#include <QScrollBar>
#include <QDialog>
#include <QTableWidget>
#include <QFile>
#include <QWindow>
#include <QInputMethodEvent>
#include <QJsonDocument>
#include <QJsonObject>
#include <QLabel>
#include <QLineEdit>
#include <QPushButton>
#include <QPointer>
#include <QScreen>
#include <QRawFont>
#include <QTextLayout>
#include <QFontDatabase>
#include <QStackedWidget>
#include <QTest>
#include <QTimer>
#include <windows.h>
#include <stdexcept>

namespace ui_test {
void require(bool condition, const char* check) {
    if (!condition) { throw std::runtime_error(check); }
}
QWidget* window(const QString& name) {
    for (auto* widget : QApplication::topLevelWidgets()) {
        if (widget->isVisible() && widget->objectName() == name) { return widget; }
    }
    return nullptr;
}
void wait(const std::function<bool()>& ready, const char* name, int ms) {
    require(QTest::qWaitFor(ready, ms), name);
}
// 小工作区有可滚动的筛选栏和表单。验证控件能整体进入视口，并在点击前真实滚到该处。
static void reveal(QWidget* target, bool restore) {
    auto* w = target->window();
    for (auto* node = target->parentWidget(); node && node != w; node = node->parentWidget()) {
        auto* area = qobject_cast<QScrollArea*>(node);
        if (!area || !area->widget() || !area->widget()->isAncestorOf(target)) { continue; }
        auto* view = area->viewport();
        const auto x = area->horizontalScrollBar()->value();
        const auto y = area->verticalScrollBar()->value();
        area->ensureWidgetVisible(target, 2, 2);
        const QRect box(target->mapTo(view, QPoint{}), target->size());
        if (!view->rect().contains(box) || !w->rect().contains(QRect(target->mapTo(w, QPoint{}), box.size()))) {
            throw std::runtime_error("unreachable " + target->objectName().toStdString());
        }
        if (restore) {
            area->horizontalScrollBar()->setValue(x);
            area->verticalScrollBar()->setValue(y);
        }
        return;
    }
    if (!w->rect().contains(QRect(target->mapTo(w, QPoint{}), target->size()))) {
        throw std::runtime_error("outside window " + target->objectName().toStdString());
    }
}
void click(QWidget* target) {
    require(target->isVisible() && target->isEnabled(), "button unavailable");
    reveal(target, false);
    QTest::mouseClick(target, Qt::LeftButton);
}
void enter(QLineEdit* field, const QString& text) {
    field->setFocus();
    field->selectAll();
    QTest::keyClick(field, Qt::Key_Backspace);
    QInputMethodEvent event;
    event.setCommitString(text);
    QApplication::sendEvent(field, &event);
    require(field->text() == text, "text input changed");
}
QJsonObject privateOptions() {
    QByteArray input;
    char buf[1024];
    DWORD n{};
    while (ReadFile(GetStdHandle(STD_INPUT_HANDLE), buf, sizeof(buf), &n, nullptr) && n) {
        input.append(buf, n);
        if (input.size() > 32768) { throw std::runtime_error("test input too long"); }
    }
    SecureZeroMemory(buf, sizeof(buf));
    const auto data = QJsonDocument::fromJson(input).object();
    input.fill('\0');
    return data;
}
void Driver::log(const QString& text) {
    QFile file(output_.filePath("ui.txt"));
    require(file.open(QFile::Append), "test log");
    file.write((text + "\n").toUtf8());
}
void Driver::sync(const QString& event) {
    log("WAIT " + event);
    wait([&] { return output_.exists(event + ".ready"); }, "server control timed out", 40000);
}
void Driver::fit(QWidget* w) {
    const auto ratio = w->devicePixelRatioF();
    if (mode_ == "layout") {
        const int width = options_["width"].toInt(), height = options_["height"].toInt();
        require(qAbs(ratio - options_["scale"].toDouble()) < .025, "unexpected Qt scale factor");
        const QSize screen(qFloor(width / ratio), qFloor(height / ratio));
        const QSize room = screen - QSize(18, 80);
        if (!qobject_cast<QDialog*>(w)) { w->resize(room); }
        QTest::qWait(60);
        if (w->width() > room.width() || w->height() > room.height()) {
            log(QString("wanted=%1x%2 actual=%3x%4 min=%5x%6").arg(room.width()).arg(room.height())
                .arg(w->width()).arg(w->height()).arg(w->minimumWidth()).arg(w->minimumHeight()));
            capture(w, "overflow");
            throw std::runtime_error("window exceeds work area");
        }
        log(QString("simulated %1x%2 dpr=%3 client=%4x%5")
            .arg(width).arg(height).arg(ratio).arg(w->width()).arg(w->height()));
    }
    for (auto* text : w->findChildren<QLabel*>()) {
        if (!text->isVisible() || text->text().isEmpty()) { continue; }
        if (text->window() != w) { continue; }
        reveal(text, true);
        const auto dims = text->size();
        const auto natural = text->fontMetrics().boundingRect(QRect(0, 0, dims.width(), 2000),
            text->wordWrap() ? Qt::TextWordWrap : Qt::TextSingleLine, text->text());
        if (!(natural.width() <= dims.width() + 2 &&
              natural.height() <= dims.height() + 3)) {
            log("geometry failure " + text->objectName() + QString(" actual=%1x%2 needed=%3x%4")
                .arg(dims.width()).arg(dims.height()).arg(natural.width()).arg(natural.height()));
            throw std::runtime_error("label geometry");
        }
    }
    QList<QRect> buttons;
    for (auto* b : w->findChildren<QPushButton*>()) {
        if (!b->isVisible() || b->window() != w) { continue; }
        const QRect box(b->mapTo(w, QPoint{}), b->size());
        reveal(b, true);
        require(b->fontMetrics().horizontalAdvance(b->text()) +
            (b->icon().isNull() ? 0 : b->iconSize().width() + 4) <= box.width(), "button text");
        for (const auto& other : buttons) { require(!box.intersects(other), "overlapping buttons"); }
        buttons.append(box);
    }
}
void Driver::capture(QWidget* w, const QString& name) {
    // Finish processing queued input before checking privacy, then grab without yielding.
    QTest::qWait(80);
    if (w == login_) {
        const auto identity = name_->text();
        require(identity.isEmpty() || (name != "login" &&
                (identity == "demo.admin" || identity == "0001" || identity == "读者乙")),
                "unexpected account input before capture");
    }
    require(password_->text().isEmpty(), "never capture a secret");
    for (auto* line : w->findChildren<QLineEdit*>()) {
        if (line->objectName() == "initialPassword" || line->echoMode() != QLineEdit::Normal) {
            require(line->text().isEmpty(), "credential field must be empty before capture");
        }
    }
    const auto picture = w->grab();
    require(!picture.isNull() && picture.save(output_.filePath(name + ".png")), "capture failed");
    log("PNG " + name + QString(" %1x%2").arg(picture.width()).arg(picture.height()));
}
void Driver::expectMessage(const QString& text) {
    if (!QTest::qWaitFor([&] { return login_->isVisible() && message_->text().contains(text); }, 12000)) {
        log("Expected feedback " + text + " actual=" + message_->text());
        throw std::runtime_error("login feedback");
    }
    require(password_->text().isEmpty(), "stale password");
}
void Driver::attempt(const QString& name, const QString& key, bool wrong) {
    require(login_->isVisible() && submit_->isEnabled(), "login unavailable");
    enter(name_, name);
    const QString value = options_.value(key).toString();
    require(!value.isEmpty(), "empty credential input");
    enter(password_, wrong ? value + "!" : value);
    QTest::keyClick(password_, Qt::Key_Return);
    require(!submit_->isEnabled() && submit_->text().contains("正在登录"), "no loading state");
    QTest::keyClick(password_, Qt::Key_Return);
    require(!submit_->isEnabled(), "repeat click");
}
QWidget* Driver::signIn(const QString& name, const QString& key, bool admin) {
    attempt(name, key);
    wait([] { return window("WorkspaceWindow"); }, "role window missing");
    auto* work = window("WorkspaceWindow");
    require(!login_->isVisible() && name_->text().isEmpty() && password_->text().isEmpty(), "stale input");
    require(child<QLabel>(work, "accountName")->text() == name, "wrong identity");
    require(child<QLabel>(work, "roleTag")->text() == (admin ? "系统管理员" : "读者"), "wrong role");
    wait([&] { return child<QLabel>(work, "connectionState")->text() == "连接正常"; }, "authenticated health");
    fit(work);
    return work;
}
void Driver::nav(QWidget* work, bool admin) {
    const QStringList labels = admin
        ? QStringList{"首页", "图书类别管理", "图书管理", "读者类别管理", "读者管理", "借阅记录查询（只读）"}
        : QStringList{"首页", "图书查询与借阅", "当前借阅", "历史借阅", "归还与撤销"};
    int count = 0;
    for (auto* b : work->findChildren<QPushButton*>()) { count += b->property("nav").toBool(); }
    require(count == labels.size(), "unexpected navigation");
    for (int i = 0; i < labels.size(); ++i) {
        auto* button = child<QPushButton>(work, "nav" + QString::number(i));
        require(button->text() == labels[i], "role navigation");
        click(button);
        require(child<QLabel>(work, "pageTitle")->text() == labels[i], "position");
        if (i) {
            auto* area = qobject_cast<QScrollArea*>(child<QStackedWidget>(work, "pages")->currentWidget());
            require(area && area->isVisible() && area->widget(), "business page missing");
            wait([&] {
                for (auto* table : area->findChildren<QTableWidget*>()) {
                    if (table->isVisible() && table->isEnabled() && table->columnCount() > 0 &&
                        table->rowCount() > 0) { return true; }
                }
                return false;
            }, "module table missing, empty or disabled");
            fit(work);
            if (i == 1) { capture(work, admin ? "admin_categories" : "reader_catalog"); }
            else if (mode_ == "flow") {
                capture(work, (admin ? "admin_page_" : "reader_page_") + QString::number(i));
            }
            click(child<QPushButton>(work, "nav0"));
            wait([&] { return child<QWidget>(work, "home")->isVisible(); }, "home missing");
        }
    }
    if (admin && mode_ == "layout" && options_["width"].toInt() == 1366 &&
        options_["scale"].toDouble() == 1.5) {
        compactDialogs(work);
        click(child<QPushButton>(work, "nav0"));
    }
    log(admin ? "PASS 6 admin entries" : "PASS 5 reader entries");
}
void Driver::logout(QWidget* work, bool remote) {
    const QPointer<QWidget> old(work);
    click(child<QPushButton>(work, "logout"));
    expectMessage(remote ? "已安全退出" : "未能确认");
    require(!window("WorkspaceWindow") && name_->text().isEmpty(), "old workspace or identity");
    QTest::qWait(50);
    require(old.isNull(), "previous workspace not released");
}
void Driver::formChecks() {
    login_->activateWindow();
    QTest::qWait(150);
    name_->setFocus();
    QTest::keyClick(name_, Qt::Key_Tab);
    require(login_->focusWidget() == password_, "tab to password");
    QTest::keyClick(password_, Qt::Key_Tab);
    require(login_->focusWidget() == submit_, "tab to submit");
    require(name_->text().isEmpty() && password_->text().isEmpty(), "empty login fields required");
    click(submit_);
    expectMessage("请输入账号");
    log("PASS empty user");
    enter(name_, QString(64, QChar(0x4e66)));
    QTest::keyClick(name_, Qt::Key_Return);
    expectMessage("请输入密码");
    log("PASS empty password");
    enter(password_, QString(96, QChar(0x4e66)));
    bool tested = false;
    for (auto* action : password_->actions()) {
        if (!action->isCheckable()) { continue; }
        action->trigger();
        require(password_->echoMode() == QLineEdit::Normal, "reveal");
        action->trigger();
        require(password_->echoMode() == QLineEdit::Password, "mask");
        tested = true;
    }
    require(tested, "missing reveal action");
    enter(name_, "");
    enter(password_, "");
    name_->setFocus();
    // QWindow 发送真实 Qt 鼠标移动事件。在同一轮事件处理后观察状态和像素，
    // 不让排队的本机光标消息在两次固定延时之间覆盖要检查的状态。
    auto pointAt = [this](QWidget* field, bool hover) {
        const auto pos = field->mapTo(login_, field->rect().center());
        require(login_->childAt(pos) == field, "hover target obscured");
        QTest::mouseMove(login_->windowHandle(), pos);
        wait([&] { return submit_->underMouse() == hover; }, "Qt move event not delivered", 500);
    };
    pointAt(name_, false);
    require(!submit_->underMouse(), "cursor still over button");
    const auto resting = submit_->grab().toImage();
    pointAt(submit_, true);
    require(submit_->underMouse() && resting != submit_->grab().toImage(), "hover feedback missing");
    QTest::mousePress(submit_, Qt::LeftButton);
    require(submit_->isDown(), "pressed state");
    QTest::mouseRelease(submit_, Qt::LeftButton);
    enter(name_, "");
    log("PASS focus, tab, empty fields, long Unicode, show/hide, hover, mouse press");
}
int Driver::run() {
    try {
        require(!options_.isEmpty() && output_.exists(), "no driver options");
        log("Platform " + QApplication::platformName() + " mode " + mode_);
        log("DPR " + QString::number(login_->devicePixelRatioF()));
        const auto panel = login_->screen();
        log("Desktop physical " + QString::number(qRound(panel->size().width() * panel->devicePixelRatio())) +
            "x" + QString::number(qRound(panel->size().height() * panel->devicePixelRatio())));
        fit(login_);
        // Qt 可对中文使用系统回退字体，检查最终排版选取的 glyph，避免只检查首选拉丁字体。
        QTextLayout sample("图书管理系统登录读者", child<QLabel>(login_, "loginHeading")->font());
        sample.beginLayout();
        auto line = sample.createLine();
        line.setLineWidth(1000);
        sample.endLayout();
        int glyphs = 0;
        for (const auto& run : sample.glyphRuns()) {
            log("Chinese font " + run.rawFont().familyName());
            require(run.rawFont().isValid(), "no font for Chinese layout");
            for (auto id : run.glyphIndexes()) {
                require(id != 0, "Chinese glyph missing");
                ++glyphs;
            }
        }
        require(glyphs == sample.text().size(), "Chinese glyph count");
        if (mode_ == "capture_guard") {
            require(name_->text().isEmpty(), "expected clean launch");
            QTimer::singleShot(0, name_, [this] { enter(name_, "unexpected-input"); });
            bool rejected = false;
            try { capture(login_, "login"); }
            catch (const std::runtime_error& failure) {
                if (QString::fromLatin1(failure.what()) != "unexpected account input before capture") { throw; }
                rejected = true;
            }
            require(rejected && name_->text() == "unexpected-input" && !output_.exists("login.png"),
                    "nonempty login snapshot was not blocked");
            log("PASS capture_guard");
            return 0;
        }
        capture(login_, "login");
        formChecks();
        if (mode_ == "transitions") {
            transitions();
        } else if (mode_ == "business" || mode_ == "dropdowns") {
            business();
        } else if (mode_ == "offline") {
            attempt("demo.admin", "admin");
            expectMessage("无法连接");
            capture(login_, "offline");
        } else if (mode_.startsWith("shutdown")) {
            auto* work = signIn("demo.admin", "admin", true);
            if (mode_ == "shutdown_offline") { sync("offline"); }
            QApplication::setQuitOnLastWindowClosed(true);  // 与正式程序相同
            auto* ticking = new QTimer(qApp);
            ticking->setProperty("elapsedTicks", 0);
            QObject::connect(ticking, &QTimer::timeout, ticking, [ticking] {
                ticking->setProperty("elapsedTicks", ticking->property("elapsedTicks").toInt() + 1);
            });
            ticking->start(50);
            QElapsedTimer elapsed;
            elapsed.start();
            QObject::connect(qApp, &QCoreApplication::aboutToQuit, qApp,
                [output = output_, elapsed, ticking] {
                    QFile file(output.filePath("ui.txt"));
                    if (file.open(QFile::Append)) {
                        file.write(QString("QUIT %1 %2\n").arg(elapsed.elapsed())
                                   .arg(ticking->property("elapsedTicks").toInt()).toUtf8());
                    }
                });
            work->close();
            require(!work->isVisible() && child<QLabel>(work, "accountName")->text().isEmpty(),
                    "workspace still visible or identity retained");
            log("PASS " + mode_);
            return -1;  // 交由实际控制器退出，驱动不能提前终止事件循环。
        } else if (mode_ == "close") {
            attempt("demo.admin", "admin");
            login_->close();
            log("PASS close during login");
        } else if (mode_ == "timeout") {
            attempt("demo.admin", "admin");
            capture(login_, "loading");
            int ticks = 0;
            QTimer ticking;
            QObject::connect(&ticking, &QTimer::timeout, [&] { ++ticks; });
            ticking.start(100);
            expectMessage("请求超时");
            require(ticks > 50, "unresponsive GUI");
            capture(login_, "timeout");
            log("PASS timeout ticks=" + QString::number(ticks));
        } else if (mode_ == "expiry") {
            signIn("demo.admin", "admin", true);
            expectMessage("会话已到期");
            capture(login_, "expired");
        } else if (mode_ == "late") {
            auto* work = signIn("demo.admin", "admin", true);
            click(child<QPushButton>(work, "logout"));
            signIn("0001", "reader", false);
            QTest::qWait(3200);
            work = window("WorkspaceWindow");
            require(work && child<QLabel>(work, "accountName")->text() == "0001", "late logout changed login");
            log("PASS delayed logout did not overwrite new session");
        } else {
            attempt("demo.admin", "admin", true);
            expectMessage("不正确");
            require(login_->focusWidget() == password_, "retry focus");
            fit(login_);
            capture(login_, "login_failed");
            auto* work = signIn("demo.admin", "admin", true);
            capture(work, "admin");
            nav(work, true);
            logout(work);
            work = signIn("0001", "reader", false);
            capture(work, "reader");
            nav(work, false);
            logout(work);
            work = signIn("demo.admin", "admin", true);
            log("PASS ADMIN -> READER -> ADMIN");
            if (mode_ == "flow") {
                sync("offline");
                click(child<QPushButton>(work, "refresh"));
                wait([&] { return child<QLabel>(work, "connectionState")->text() == "服务已离线"; }, "in-session offline");
                logout(work, false);
                capture(login_, "local_logout");
                attempt("demo.admin", "admin");
                expectMessage("无法连接");
                capture(login_, "offline");
                sync("bad_database");
                attempt("demo.admin", "admin");
                expectMessage("数据库暂不可用");
                capture(login_, "database");
                sync("restored");
                work = signIn("读者乙", "chinese", false);
                sync("restart");
                click(child<QPushButton>(work, "refresh"));
                expectMessage("会话已失效");
                capture(login_, "invalidated");
                work = signIn("demo.admin", "admin", true);
            }
            logout(work);
        }
        log("PASS " + mode_);
        return 0;
    } catch (const std::exception& error) {
        log("FAIL " + QString::fromLatin1(error.what()));
        return 12;
    }
}
}  // namespace ui_test
void startUiDriver(QApplication& app) {
    app.setQuitOnLastWindowClosed(false);
    QTimer::singleShot(200, &app, [&app] {
        try {
            const int code = ui_test::Driver{}.run();
            if (code >= 0) { app.exit(code); }
        }
        catch (...) { app.exit(13); }
    });
}
