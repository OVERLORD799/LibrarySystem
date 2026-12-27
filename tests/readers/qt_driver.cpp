// 使用实际 Qt 页面和登录服务，只装载离屏插件，不操作 Windows 桌面。
#include "auth_api.hpp"
#include "business_api.hpp"
#include "readers/pages.hpp"
#include <QApplication>
#include <QCheckBox>
#include <QComboBox>
#include <QDialog>
#include <QDir>
#include <QFile>
#include <QFontDatabase>
#include <QFontMetrics>
#include <QJsonDocument>
#include <QLabel>
#include <QLineEdit>
#include <QPointer>
#include <QPushButton>
#include <QSpinBox>
#include <QTableWidget>
#include <QTest>
#include <iostream>
#include <memory>
#include <stdexcept>

namespace {
using namespace desktop;

void require(bool ok, const char* step) {
    if (!ok) { throw std::runtime_error(step); }
}
template<class T>
T* child(QWidget* parent, const char* name) {
    auto* widget = parent->findChild<T*>(QString::fromLatin1(name));
    require(widget, name);
    return widget;
}
template<class Condition>
void wait(Condition condition, const char* failure) {
    require(QTest::qWaitFor(condition, 10000), failure);
}
void click(QWidget* parent, const char* button) {
    auto* control = child<QPushButton>(parent, button);
    require(control->isVisible() && control->isEnabled(), button);
    QTest::mouseClick(control, Qt::LeftButton);
}
QTableWidget* loaded(QWidget* page) {
    auto* table = child<QTableWidget>(page, "records");
    wait([&] { return table->isEnabled() && !child<QLabel>(page, "pageNumber")->text().contains("—"); }, "list");
    return table;
}
QDialog* open(QWidget* page, const char* button, bool remove = false) {
    click(page, button);
    auto* form = qobject_cast<QDialog*>(QApplication::activeModalWidget());
    require(form && form->isVisible(), "modal editor");
    auto* submit = child<QPushButton>(form, remove ? "readerConfirmDelete" : "readerSave");
    wait([&] { return submit->isEnabled(); }, "editor load");
    return form;
}
void closeForm(QWidget* page, QDialog* dialog, const char* action) {
    QPointer<QDialog> current(dialog);
    click(dialog, action);
    if (current && current->isVisible()) {
        require(!child<QPushButton>(dialog, action)->isEnabled(), "double submit");
        require(child<QLineEdit>(dialog, "initialPassword")->text().isEmpty(), "private input retained");
        require(!current->close(), "closed during submission");
    }
    wait([&] { return current.isNull(); }, action);
    loaded(page);
}
void error(QDialog* form, const char* expected) {
    auto* label = child<QLabel>(form, "readerError");
    wait([&] { return label->isVisible() && label->text().contains(expected); }, "editor feedback");
}
void search(QWidget* page, const QString& term) {
    auto* input = child<QLineEdit>(page, "searchText");
    input->setText(term);
    QTest::keyClick(input, Qt::Key_Return);
    loaded(page);
}
void capture(QWidget* widget, const QDir& folder, const char* name) {
    for (auto* input : widget->findChildren<QLineEdit*>()) {
        if (input->objectName() == "initialPassword") { require(input->text().isEmpty(), "capture blocked"); }
    }
    QTest::qWait(50);
    require(widget->grab().save(folder.filePath(name)), "offscreen capture");
}
std::unique_ptr<QWidget> enter(BusinessApi& api, int nav) {
    std::unique_ptr<QWidget> page(readers::createPage(api, nav, nullptr));
    require(bool(page), "page unavailable");
    page->resize(930, 580);
    page->show();
    loaded(page.get());
    return page;
}

void testPages(BusinessApi& api, const QJsonObject& values) {
    const QDir output(values.value("folder").toString());
    const auto category = values.value("category").toString();
    const auto number = values.value("number").toString();
    const bool cleanup = values.value("cleanup").toBool();
    if (!cleanup) {
        auto categories = enter(api, 3);
        auto* page = categories.get();
        auto* table = loaded(page);
        require(table->rowCount() == 20, "category page size");
        click(page, "nextPage");
        require(loaded(page)->rowCount() == 20 && child<QLabel>(page, "pageNumber")->text().startsWith("2 /"),
                "category paging");
        auto* add = open(page, "addReaderCategory");
        click(add, "readerSave");
        error(add, "请输入类别名称");
        child<QLineEdit>(add, "categoryName")->setText(category);
        child<QSpinBox>(add, "maxBorrowCount")->setValue(32767);
        child<QSpinBox>(add, "borrowPeriodDays")->setValue(1);
        closeForm(page, add, "readerSave");
        require(table->rowCount() == 1 && table->item(0, 0)->text() == category &&
                table->item(0, 1)->text() == "32767 册", "category fields");
        table->selectRow(0);
        auto* edit = open(page, "editReaderCategory");
        require(child<QLineEdit>(edit, "categoryName")->text() == category, "category readback");
        child<QSpinBox>(edit, "maxBorrowCount")->setValue(2);
        child<QSpinBox>(edit, "borrowPeriodDays")->setValue(14);
        capture(edit, output, "category_edit.png");
        closeForm(page, edit, "readerSave");
        require(table->rowCount() == 1 && table->item(0, 1)->text() == "2 册" &&
                table->item(0, 2)->text() == "14 天", "rule edit");
        auto* duplicate = open(page, "addReaderCategory");
        child<QLineEdit>(duplicate, "categoryName")->setText(category);
        click(duplicate, "readerSave");
        error(duplicate, "已有同名");
        capture(duplicate, output, "duplicate.png");
        closeForm(page, duplicate, "readerCancel");
        capture(page, output, "rules.png");
    }
    auto readers = enter(api, 4);
    auto* page = readers.get();
    auto* table = loaded(page);
    auto* filter = child<QComboBox>(page, "categoryFilter");
    require(filter->findText(category) > 100, "category filter was truncated");
    if (!cleanup) {
        auto* add = open(page, "addReader");
        capture(add, output, "reader_add.png");
        auto* options = child<QComboBox>(add, "readerCategory");
        require(options->findText(category) >= 100 && options->count() + 1 == filter->count(), "editor options");
        child<QLineEdit>(add, "readerNumber")->setText(number);
        child<QLineEdit>(add, "displayName")->setText("顾言");
        click(add, "readerSave");
        error(add, "请选择读者类别");
        options->setCurrentIndex(options->findText(category));
        click(add, "readerSave");
        error(add, "初始密码");
        auto* initial = child<QLineEdit>(add, "initialPassword");
        require(initial->echoMode() == QLineEdit::Password, "hidden input");
        initial->setText(values.value("input").toString());
        closeForm(page, add, "readerSave");
        require(table->rowCount() == 1 && table->item(0, 0)->text() == number &&
                table->item(0, 1)->text() == "顾言" && table->item(0, 2)->text() == category &&
                table->item(0, 3)->text() == "允许新借", "new profile");
        table->selectRow(0);
        auto* edit = open(page, "editReader");
        require(!child<QLineEdit>(edit, "initialPassword")->isVisible() &&
                child<QComboBox>(edit, "readerCategory")->currentText() == category, "immutable credential");
        child<QLineEdit>(edit, "displayName")->setText("顾筱言");
        child<QCheckBox>(edit, "isActive")->setChecked(false);
        capture(edit, output, "reader_edit.png");
        closeForm(page, edit, "readerSave");
        require(table->rowCount() == 1 && table->item(0, 1)->text() == "顾筱言" &&
                table->item(0, 3)->text() == "暂停新借", "status change");
        click(page, "readerReset");
        loaded(page);
        filter->setCurrentIndex(filter->findText(category));
        child<QComboBox>(page, "activeFilter")->setCurrentIndex(2);
        click(page, "readerSearch");
        require(loaded(page)->rowCount() == 1 && table->item(0, 0)->text() == number, "filter values");
        capture(page, output, "reader_filtered.png");
        search(page, number + "无匹配");
        require(table->rowCount() == 0 && child<QLabel>(page, "listNotice")->text().contains("没有找到"),
                "empty search");
        capture(page, output, "reader_empty.png");
        page->resize(563, 336);
        QTest::qWait(50);
        // Keep diagnostics limited to geometry, including on a failed size assertion.
        const auto metrics = QString("page %1 min %2 filter %3 active %4 search %5 reset %6")
            .arg(page->width()).arg(page->minimumSizeHint().width()).arg(filter->width())
            .arg(child<QComboBox>(page, "activeFilter")->width())
            .arg(child<QPushButton>(page, "readerSearch")->width())
            .arg(child<QPushButton>(page, "readerReset")->width());
        QFile sizes(output.filePath("geometry.txt"));
        require(sizes.open(QFile::WriteOnly | QFile::Text) && sizes.write(metrics.toUtf8()) > 0, "size log");
        sizes.close();
        require(page->width() <= 563 && filter->width() >= 90 && child<QPushButton>(page, "readerSearch")->isVisible(),
                "compact filter row");
        capture(page, output, "reader_compact.png");
        auto categories = enter(api, 3);
        search(categories.get(), category);
        loaded(categories.get())->selectRow(0);
        auto* denied = open(categories.get(), "deleteReaderCategory", true);
        click(denied, "readerConfirmDelete");
        error(denied, "仍有读者");
        closeForm(categories.get(), denied, "readerCancel");
    } else {
        search(page, number);
        require(table->rowCount() == 1 && table->item(0, 0)->text() == number, "unique cleanup target");
        table->selectRow(0);
        auto* confirm = open(page, "deleteReader", true);
        closeForm(page, confirm, "readerCancel");
        search(page, number);
        require(table->rowCount() == 1 && table->item(0, 0)->text() == number, "cancelled delete");
        table->selectRow(0);
        closeForm(page, open(page, "deleteReader", true), "readerConfirmDelete");
        require(table->rowCount() == 0, "profile cleanup");
        auto categories = enter(api, 3);
        search(categories.get(), category);
        auto* rules = loaded(categories.get());
        require(rules->rowCount() == 1 && rules->item(0, 0)->text() == category, "unique category target");
        rules->selectRow(0);
        closeForm(categories.get(), open(categories.get(), "deleteReaderCategory", true), "readerConfirmDelete");
        require(rules->rowCount() == 0, "category cleanup");
    }
}
}  // namespace

int main(int argc, char** argv) {
    qputenv("QT_QPA_PLATFORM", "offscreen");
    QApplication app(argc, argv);
    QApplication::setStyle("Fusion");
    app.setQuitOnLastWindowClosed(false);
    try {
        require(app.platformName() == "offscreen", "offscreen required");
        // 离屏插件不会自动枚举 Windows 系统中文字体。只在此测试进程载入，不部署字体文件。
        const auto fonts = qEnvironmentVariable("WINDIR") + "/Fonts/";
        require(QFontDatabase::addApplicationFont(fonts + "msyh.ttc") >= 0, "font load");
        require(QFontDatabase::addApplicationFont(fonts + "msyhbd.ttc") >= 0, "bold font load");
        const QFontMetrics metrics(QFont("Microsoft YaHei UI"));
        require(metrics.inFont(QChar(0x8bfb)) && metrics.inFont(QChar(0x8005)), "Chinese glyphs");
        QFile style(":/style.qss");
        require(style.open(QIODevice::ReadOnly), "stylesheet");
        app.setStyleSheet(QString::fromUtf8(style.readAll()));
        QFile stream;
        require(stream.open(stdin, QIODevice::ReadOnly), "private pipe");
        const auto values = QJsonDocument::fromJson(stream.readAll()).object();
        const int port = values.value("port").toInt();
        require(port > 0 && port <= 65535 && !values.value("account").toString().isEmpty(), "configuration");

        ApiClient network(port);
        AuthApi identity(network);
        SessionContext session;
        BusinessApi api(network, session);
        bool done = false;
        identity.login("demo.admin", values.value("account").toString(), [&](LoginResult result) {
            if (auto* user = std::get_if<UserSession>(&result)) { session.start(std::move(*user)); }
            done = true;
        });
        wait([&] { return done; }, "login deadline");
        require(session.user() && session.user()->role == Role::admin, "login");
        testPages(api, values);
        std::optional<ApiStatus> status;
        identity.logout(session.user()->bearer, [&](ApiStatus code) { status = code; });
        wait([&] { return status.has_value(); }, "logout deadline");
        require(status == ApiStatus::ok, "logout");
        return 0;
    } catch (const std::exception& error) {
        std::cerr << "UI case failed: " << error.what() << '\n';
        return 1;
    }
}
