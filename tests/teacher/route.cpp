// In-process Qt Test only. Run via verify_route.py against a disposable course restore.
#include <QApplication>
#include <QCheckBox>
#include <QComboBox>
#include <QDialog>
#include <QDir>
#include <QFile>
#include <QInputMethodEvent>
#include <QJsonDocument>
#include <QJsonObject>
#include <QLabel>
#include <QLineEdit>
#include <QPointer>
#include <QPushButton>
#include <QSpinBox>
#include <QTableWidget>
#include <QTest>
#include <QTextLayout>
#include <QRawFont>
#include <QTimer>
#include <windows.h>
#include <stdexcept>

namespace {
using Button = QPushButton;
QDir evidence;
QFile progress;

void check(bool ok, const QString& name) {
    if (!ok) { throw std::runtime_error(name.toStdString()); }
}

void record(const QString& text) {
    progress.write((text + "\n").toUtf8());
    progress.flush();
}

template<class T>
T* find(QWidget* root, const QString& id) {
    if (!root) { return nullptr; }
    for (auto* w : root->findChildren<T*>(id)) {
        if (w->window() == root && w->isVisible()) { return w; }
    }
    return nullptr;
}

template<class T>
T* item(QWidget* root, const QString& id) {
    T* found = nullptr;
    check(QTest::qWaitFor([&] {
        found = find<T>(root, id);
        return found && found->isEnabled();
    }, 10000), "missing control " + id);
    return found;
}

QWidget* screen(const QString& control) {
    QWidget* result = nullptr;
    check(QTest::qWaitFor([&] {
        for (auto* w : QApplication::topLevelWidgets()) {
            if (w->isVisible() && find<QWidget>(w, control)) { result = w; return true; }
        }
        return false;
    }, 12000), "no screen with " + control);
    return result;
}

void press(QWidget* w, const QString& id, const QString& expected = {}) {
    auto* b = item<Button>(w, id);
    check(expected.isEmpty() || b->text() == expected, "unexpected caption for " + id);
    QTest::mouseClick(b, Qt::LeftButton);
}

void enter(QWidget* w, const QString& id, const QString& value) {
    auto* line = item<QLineEdit>(w, id);
    line->setFocus();
    line->selectAll();
    QTest::keyClick(line, Qt::Key_Backspace);
    QInputMethodEvent event;
    event.setCommitString(value);
    QApplication::sendEvent(line, &event);
    check(line->text() == value, "cannot enter " + id);
}

void number(QWidget* w, const QString& id, int n) {
    auto* spin = item<QSpinBox>(w, id);
    spin->setFocus();
    spin->selectAll();
    QTest::keyClicks(spin, QString::number(n));
    QTest::keyClick(spin, Qt::Key_Tab);
    check(spin->value() == n, "spin box " + id);
}

void choose(QWidget* w, const QString& id, const QString& label) {
    auto* box = item<QComboBox>(w, id);
    check(QTest::qWaitFor([&] { return box->findText(label, Qt::MatchContains) >= 0; }),
          "no match on " + id);
    box->setCurrentIndex(box->findText(label, Qt::MatchContains));
    check(box->currentText().contains(label), "selection " + id);
}

void accept(QWidget* dialog, const QString& action, const QString& text) {
    const QPointer<QWidget> guard(dialog);
    press(dialog, action, text);
    check(QTest::qWaitFor([&]{ return !guard || !guard->isVisible(); }, 12000), "dialog " + action);
}

void checkpoint(const QString& label, QWidget* window = nullptr) {
    if (window) {
        QTest::qWait(120); // settle any layout changes, especially after the quota error
        for (auto* field : window->findChildren<QLineEdit*>()) {
            if (field->echoMode() != QLineEdit::Normal || field->objectName() == "initialPassword") {
                check(field->text().isEmpty(), "refused private capture");
            }
        }
        check(window->grab().save(evidence.filePath(label + ".png")), "capture");
    }
    record("CHECK " + label);
    check(QTest::qWaitFor([&]{ return evidence.exists(label + ".ok"); }, 15000), "SQL " + label);
}

QWidget* signIn(const QString& user, const QString& value, bool admin = false) {
    auto* login = screen("loginName");
    enter(login, "loginName", user);
    enter(login, "passwordEdit", value);
    press(login, "submit");
    auto* w = screen("logout");
    check(item<QLabel>(w, "accountName")->text() == user, "identity");
    check(item<QLabel>(w, "roleTag")->text() == (admin ? "系统管理员" : "读者"), "role");
    check(QTest::qWaitFor([&]{ return item<QLabel>(w, "connectionState")->text() == "连接正常"; }), "health");
    w->resize(1320, 790);
    QTest::qWait(60);
    return w;
}

void logout(QWidget* w) {
    press(w, "logout", "退出登录");
    auto* form = screen("loginName");
    check(QTest::qWaitFor([&] {
        auto* message = find<QLabel>(form, "message");
        auto* login = find<Button>(form, "submit");
        return message && message->text().contains("已安全退出") && login && login->isEnabled();
    }, 12000), "logout");
    check(item<QLineEdit>(form, "passwordEdit")->text().isEmpty(), "stale credentials");
}

QTableWidget* table(QWidget* w) {
    auto* view = item<QTableWidget>(w, "records");
    check(QTest::qWaitFor([&]{
        auto* label = find<QLabel>(w, "rowCount");
        return label && label->text().startsWith("共 ") && view->isEnabled();
    }, 10000), "table not loaded");
    return view;
}

void go(QWidget* w, int n, const QString& label) {
    press(w, "nav" + QString::number(n), label);
    table(w);
}

void search(QWidget* w, const QString& text, const QString& action = "searchButton") {
    enter(w, "searchText", text);
    press(w, action, "查询");
    table(w);
}

int selectRow(QWidget* w, const QString& exact) {
    auto* view = table(w);
    const auto matches = view->findItems(exact, Qt::MatchExactly);
    check(matches.size() == 1, "missing or ambiguous row");
    const int row = matches.first()->row();
    auto* cell = view->item(row, 0);
    view->scrollToItem(cell, QAbstractItemView::EnsureVisible);
    QTest::mouseClick(view->viewport(), Qt::LeftButton, {}, view->visualItemRect(cell).center());
    check(view->currentRow() == row, "selection");
    return row;
}

void expect(QWidget* w, int row, int col, const QString& text) {
    auto* cell = table(w)->item(row, col);
    check(cell && cell->text() == text, QString("cell mismatch %1 %2").arg(row).arg(col));
}

void removeSelected(QWidget* w, const QString& action, const QString& confirm) {
    press(w, action, "删除");
    accept(screen(confirm), confirm, "确认删除");
    check(table(w)->rowCount() == 0, "expected no result");
}

void referencedCategory(QWidget* w, bool reader) {
    press(w, reader ? "deleteReaderCategory" : "deleteBookCategory", "删除");
    const QString confirm = reader ? "readerConfirmDelete" : "confirmDelete";
    auto* form = screen(confirm);
    press(form, confirm, "确认删除");
    check(QTest::qWaitFor([&] {
        auto* notice = find<QLabel>(form, reader ? "readerError" : "bookMessage");
        return notice && notice->text().contains(reader ? "仍有读者使用该类别" : "已有记录引用此项");
    }), "missing reference feedback");
    checkpoint(reader ? "protected_reader_category" : "protected_book_category", form);
    accept(form, reader ? "readerCancel" : "cancelBookForm", "取消");
    check(table(w)->rowCount() == 1, "referenced category disappeared");
}

void inspectChoices(QWidget* form, const QString& id, const QString& selected) {
    auto* combo = item<QComboBox>(form, id);
    combo->showPopup();
    QTest::qWait(70);
    check(combo->currentText() == selected && combo->count() > 1, "category not preselected");
    combo->hidePopup();
}

void books(QWidget* w) {
    const QString category("评阅测试类别"), revised = category + "A", title("评阅测试图书");
    go(w, 1, "图书类别管理");
    press(w, "addBookCategory", "新增类别");
    auto* form = screen("categoryName");
    enter(form, "categoryName", category);
    accept(form, "saveBookForm", "保存");
    search(w, category);
    selectRow(w, category);
    press(w, "editBookCategory", "编辑");
    form = screen("categoryName");
    enter(form, "categoryName", revised);
    accept(form, "saveBookForm", "保存");
    search(w, revised);
    selectRow(w, revised);
    checkpoint("category", w);

    go(w, 2, "图书管理");
    press(w, "addBook", "新增图书");
    form = screen("bookTitle");
    enter(form, "bookTitle", title);
    enter(form, "bookAuthor", "林舟");
    choose(form, "bookCategory", revised);
    number(form, "initialQuantity", 0);
    accept(form, "saveBookForm", "保存");
    check(!item<QCheckBox>(w, "availableOnly")->isChecked(), "zero stock hidden");
    auto* prefilled = item<QLineEdit>(w, "searchText");
    check(prefilled->text() == title, "saved title not filled");
    prefilled->setFocus();
    QTest::keyClick(prefilled, Qt::Key_A, Qt::ControlModifier);
    check(prefilled->selectedText() == title, "Ctrl+A");
    search(w, "测试图书");
    int row = selectRow(w, title);
    expect(w, row, 2, revised);
    expect(w, row, 3, "林舟");
    expect(w, row, 6, "0");
    expect(w, row, 7, "0");
    checkpoint("zero_copies", w);
    press(w, "editBook", "编辑");
    form = screen("bookTitle");
    item<Button>(form, "saveBookForm");
    inspectChoices(form, "bookCategory", revised);
    enter(form, "bookAuthor", "林舟甲");
    accept(form, "saveBookForm", "保存");
    go(w, 1, "图书类别管理");
    go(w, 2, "图书管理");
    search(w, title);
    row = selectRow(w, title);
    expect(w, row, 2, revised);
    expect(w, row, 3, "林舟甲");
    checkpoint("author");
    go(w, 1, "图书类别管理");
    search(w, revised);
    selectRow(w, revised);
    referencedCategory(w, false);
    go(w, 2, "图书管理");
    search(w, title);
    selectRow(w, title);
    removeSelected(w, "deleteBook", "confirmDelete");
    go(w, 1, "图书类别管理");
    search(w, revised);
    selectRow(w, revised);
    removeSelected(w, "deleteBookCategory", "confirmDelete");
    checkpoint("removed_books");
}

void readers(QWidget* w, const QJsonObject& options) {
    const QString group("评阅测试读者类别"), code("20269991");
    go(w, 3, "读者类别管理");
    press(w, "addReaderCategory", "新增类别");
    auto* form = screen("categoryName");
    enter(form, "categoryName", group);
    number(form, "maxBorrowCount", 2);
    number(form, "borrowPeriodDays", 14);
    accept(form, "readerSave", "保存");
    search(w, group, "readerSearch");
    expect(w, selectRow(w, group), 2, "14 天");
    checkpoint("period14");
    press(w, "editReaderCategory", "编辑");
    form = screen("categoryName");
    item<Button>(form, "readerSave");
    number(form, "borrowPeriodDays", 21);
    accept(form, "readerSave", "保存");
    go(w, 4, "读者管理");
    go(w, 3, "读者类别管理");
    search(w, group, "readerSearch");
    const int row = selectRow(w, group);
    expect(w, row, 1, "2 册");
    expect(w, row, 2, "21 天");
    checkpoint("period21", w);
    go(w, 4, "读者管理");
    search(w, code, "readerSearch");
    check(!table(w)->rowCount(), "reader number taken");
    press(w, "addReader", "新增读者");
    form = screen("readerNumber");
    enter(form, "readerNumber", code);
    enter(form, "displayName", "林晓");
    choose(form, "readerCategory", group);
    check(item<QCheckBox>(form, "isActive")->isChecked(), "active");
    enter(form, "initialPassword", options["temp"].toString());
    accept(form, "readerSave", "保存并开户");
    search(w, code, "readerSearch");
    selectRow(w, code);
    for (const auto& text : {group, QString("林晓"), QString("允许新借")}) {
        check(!table(w)->findItems(text, Qt::MatchExactly).isEmpty(), "reader list");
    }
    checkpoint("enrolled", w);
    logout(w);
    auto* guest = signIn(code, options["temp"].toString());
    go(guest, 2, "当前借阅");
    check(!table(guest)->rowCount(), "new reader has loans");
    logout(guest);
    w = signIn("librarian", options["admin"].toString(), true);
    go(w, 4, "读者管理");
    search(w, code, "readerSearch");
    selectRow(w, code);
    press(w, "editReader", "编辑");
    form = screen("readerNumber");
    item<Button>(form, "readerSave");
    inspectChoices(form, "readerCategory", group);
    enter(form, "displayName", "林晓宁");
    accept(form, "readerSave", "保存");
    search(w, code, "readerSearch");
    selectRow(w, "林晓宁");
    checkpoint("renamed");
    go(w, 3, "读者类别管理");
    search(w, group, "readerSearch");
    selectRow(w, group);
    referencedCategory(w, true);
    go(w, 4, "读者管理");
    search(w, code, "readerSearch");
    selectRow(w, "林晓宁");
    removeSelected(w, "deleteReader", "readerConfirmDelete");
    go(w, 3, "读者类别管理");
    search(w, group, "readerSearch");
    selectRow(w, group);
    removeSelected(w, "deleteReaderCategory", "readerConfirmDelete");
    checkpoint("removed_readers");
    logout(w);
}

void inventory(QWidget* w, const QString& count) {
    go(w, 1, "图书查询与借阅");
    search(w, "呐喊", "searchLoans");
    const int row = selectRow(w, "呐喊");
    expect(w, row, 1, count + " / 3");
}

void history(QWidget* w, bool admin) {
    go(w, admin ? 5 : 3, admin ? "借阅记录查询（只读）" : "历史借阅");
    if (admin) { choose(w, "loanReader", "20260001"); }
    choose(w, "loanBook", "呐喊");
    press(w, "searchLoans", "查询");
    auto* t = table(w);
    check(t->rowCount() >= 2, "history rows");
    for (const QString& result : {QString("已归还"), QString("已撤销")}) {
        check(!t->findItems(result, Qt::MatchExactly).isEmpty(), "terminal state");
    }
    check(!find<Button>(w, "returnLoan") && !find<Button>(w, "cancelLoan"), "read only");
    checkpoint(admin ? "admin_history" : "reader_history", w);
}

void borrowAndFinish(QWidget* w, bool cancel) {
    inventory(w, "3");
    press(w, "borrowBook", "借阅此书");
    accept(screen("loanConfirm"), "loanConfirm", "确认借阅");
    const int row = selectRow(w, "呐喊");
    expect(w, row, 1, "2 / 3");
    checkpoint(cancel ? "second_borrow" : "borrow", w);
    go(w, 2, "当前借阅");
    const int active = selectRow(w, "呐喊");
    expect(w, active, 4, "30 天");
    check(!table(w)->item(active, 5)->text().isEmpty(), "missing due time");
    press(w, cancel ? "cancelLoan" : "returnLoan", cancel ? "撤销误借" : "归还图书");
    accept(screen("loanConfirm"), "loanConfirm", cancel ? "确认撤销" : "确认归还");
    check(table(w)->rowCount() == 0, "active row after close");
    inventory(w, "3");
    checkpoint(cancel ? "cancelled" : "returned", w);
}

void run(const QJsonObject& options) {
    evidence = QDir(options["evidence"].toString());
    check(evidence.exists(), "output directory");
    progress.setFileName(evidence.filePath("steps.txt"));
    check(progress.open(QFile::NewOnly | QFile::WriteOnly), "new log");
    record("Qt platform " + QApplication::platformName());
    const QString sample("教师评阅图书管理系统借阅查询");
    QTextLayout layout(sample, item<QLabel>(screen("loginName"), "loginHeading")->font());
    layout.beginLayout();
    auto line = layout.createLine();
    line.setLineWidth(1600);
    layout.endLayout();
    int total = 0;
    for (const auto& glyphs : layout.glyphRuns()) {
        check(glyphs.rawFont().isValid(), "missing font");
        for (auto id : glyphs.glyphIndexes()) {
            check(id != 0, "missing Chinese glyph");
            ++total;
        }
    }
    check(total == sample.size(), "glyph count mismatch");
    record("PASS verified Chinese glyphs");
    auto* w = signIn("librarian", options["admin"].toString(), true);
    checkpoint("admin", w);
    go(w, 2, "图书管理");
    go(w, 4, "读者管理");
    go(w, 5, "借阅记录查询（只读）");
    logout(w);
    w = signIn("20260001", options["reader"].toString());
    checkpoint("reader", w);
    borrowAndFinish(w, false);
    borrowAndFinish(w, true);
    history(w, false);
    logout(w);
    w = signIn("20260002", options["full"].toString());
    go(w, 2, "当前借阅");
    check(table(w)->rowCount() == 3, "quota precondition");
    inventory(w, "3");
    press(w, "borrowBook", "借阅此书");
    auto* form = screen("loanConfirm");
    press(form, "loanConfirm", "确认借阅");
    check(QTest::qWaitFor([&]{ return item<QLabel>(form, "loanHelp")->text().contains("已达到可借上限"); }),
          "quota feedback");
    checkpoint("quota", form);
    accept(form, "loanDismiss", "关闭并刷新");
    expect(w, selectRow(w, "呐喊"), 1, "3 / 3");
    logout(w);
    w = signIn("librarian", options["admin"].toString(), true);
    history(w, true);
    checkpoint("core_complete");
    books(w);
    readers(w, options);
    record("PASS");
}
} // namespace

void startUiDriver(QApplication& app) {
    app.setQuitOnLastWindowClosed(false);
    QTimer::singleShot(150, &app, [&app] {
        try {
            char bytes[4096] = {};
            DWORD n = 0;
            check(ReadFile(GetStdHandle(STD_INPUT_HANDLE), bytes, sizeof(bytes), &n, nullptr)
                  && n && n < sizeof(bytes), "private input");
            const auto data = QJsonDocument::fromJson(QByteArray(bytes, int(n))).object();
            SecureZeroMemory(bytes, sizeof(bytes));
            check(!data.isEmpty() && data["trial"].toString() == "LibrarySystem_R5_QA_R52Trial", "target");
            run(data);
            app.exit(0);
        } catch (const std::exception& e) {
            if (progress.isOpen()) { record("FAIL " + QString::fromUtf8(e.what())); }
            app.exit(12);
        }
    });
}
