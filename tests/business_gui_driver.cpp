// 只在 LIBRARY_UI_DRIVER 构建中链接。所有操作经窗口控件和真实 HTTP 完成。
#include "gui_driver.hpp"
#include <QApplication>
#include <QCheckBox>
#include <QComboBox>
#include <QDialog>
#include <QPointer>
#include <QScreen>
#include <QScrollArea>
#include <QSpinBox>
#include <QStackedWidget>
#include <QTableWidget>
#include <QTest>

namespace ui_test {
namespace {
template<class T>
T* visible(QWidget* parent, const QString& name) {
    for (auto* item : parent->findChildren<T*>(name)) {
        if (item->isVisible() && item->window() == parent->window()) { return item; }
    }
    return nullptr;
}
template<class T>
T* control(QWidget* parent, const QString& name) {
    if (!QTest::qWaitFor([&] {
        auto* item = visible<T>(parent, name);
        return item && item->isEnabled();
    }, 12000)) {
        throw std::runtime_error("control not ready: " + name.toStdString());
    }
    return visible<T>(parent, name);
}
void press(QWidget* parent, const QString& name) {
    click(control<QPushButton>(parent, name));
}
void fill(QWidget* parent, const QString& name, const QString& value) {
    enter(control<QLineEdit>(parent, name), value);
}
void number(QWidget* parent, const QString& name, int value) {
    auto* spin = control<QSpinBox>(parent, name);
    spin->setFocus();
    spin->selectAll();
    QTest::keyClicks(spin, QString::number(value));
    QTest::keyClick(spin, Qt::Key_Tab);
    require(spin->value() == value, "number input");
}
QComboBox* choose(QWidget* parent, const QString& name, const QString& label) {
    auto* combo = control<QComboBox>(parent, name);
    if (!QTest::qWaitFor([&] { return combo->findText(label, Qt::MatchContains) >= 0; }, 12000)) {
        throw std::runtime_error("item not found: " + name.toStdString());
    }
    const int index = combo->findText(label, Qt::MatchContains);
    combo->setCurrentIndex(index);
    require(combo->currentText().contains(label), "selection");
    return combo;
}
QWidget* dialog(const QString& field) {
    auto find = [&]() -> QWidget* {
        for (auto* w : QApplication::topLevelWidgets()) {
            if (w->isVisible() && qobject_cast<QDialog*>(w) && visible<QWidget>(w, field)) { return w; }
        }
        return nullptr;
    };
    if (!QTest::qWaitFor([&] { return find(); }, 12000)) {
        throw std::runtime_error("no dialog with " + field.toStdString());
    }
    return find();
}
void closeForm(QWidget* form, const QString& action) {
    const QPointer<QWidget> guard(form);
    press(form, action);
    if (!QTest::qWaitFor([&] { return !guard || !guard->isVisible(); }, 12000)) {
        throw std::runtime_error("form open after " + action.toStdString());
    }
}
void dismiss(QWidget* form) {
    const QPointer<QWidget> guard(form);
    QTest::keyClick(form, Qt::Key_Escape);
    wait([&] { return !guard || !guard->isVisible(); }, "dismiss dialog");
}
QTableWidget* ready(QWidget* parent) {
    auto* table = control<QTableWidget>(parent, "records");
    wait([&] {
        const auto* count = visible<QLabel>(parent, "rowCount");
        return count && count->text().startsWith("共 ") && table->isEnabled();
    }, "table not loaded");
    return table;
}
QWidget* go(QWidget* work, int id) {
    press(work, "nav" + QString::number(id));
    auto* scroll = qobject_cast<QScrollArea*>(child<QStackedWidget>(work, "pages")->currentWidget());
    require(scroll && scroll->widget(), "missing page");
    auto* page = scroll->widget();
    ready(page);
    return page;
}
int match(QTableWidget* table, const QString& text) {
    const auto hits = table->findItems(text, Qt::MatchContains);
    return hits.isEmpty() ? -1 : hits.front()->row();
}
int select(QWidget* page, const QString& text) {
    auto* table = ready(page);
    wait([&] { return match(table, text) >= 0; }, "expected row");
    const int row = match(table, text);
    auto* item = table->item(row, 0);
    require(item, "missing first cell");
    table->scrollToItem(item, QAbstractItemView::EnsureVisible);
    const auto point = table->visualItemRect(item).center();
    QTest::mouseClick(table->viewport(), Qt::LeftButton, {}, point);
    require(table->currentRow() == row && table->selectionModel()->isRowSelected(row), "row selection");
    return row;
}
void search(QWidget* page, const QString& value, const QString& button) {
    fill(page, "searchText", value);
    press(page, button);
    ready(page);
}
void spacious(QWidget* work) {
    work->resize(QSize(1410, 820).boundedTo(work->screen()->availableGeometry().size() - QSize(60, 105)));
    QTest::qWait(30);
}
}  // namespace

void Driver::catalog(QWidget* work) {
    const auto category = options_["bookGroup"].toString();
    const auto title = options_["title"].toString();
    auto* page = go(work, 1);
    press(page, "addBookCategory");
    auto* form = dialog("categoryName");
    fill(form, "categoryName", category);
    closeForm(form, "saveBookForm");
    search(page, category, "searchButton");
    select(page, category);
    capture(work, "book_categories");
    page = go(work, 2);
    choose(page, "bookCategoryFilter", category);
    search(page, title, "searchButton");
    require(ready(page)->rowCount() == 0 && visible<QLabel>(page, "listNotice"), "empty state");
    capture(work, "empty_books");
    press(page, "addBook");
    form = dialog("bookTitle");
    fill(form, "bookTitle", title);
    fill(form, "bookAuthor", "林知行");
    fill(form, "bookPublisher", "山大出版社");
    choose(form, "bookCategory", category);
    number(form, "initialQuantity", 1);
    fill(form, "initialLocation", "三楼 · A-01");
    closeForm(form, "saveBookForm");
    search(page, title, "searchButton");
    select(page, title);
    require(match(ready(page), category) >= 0, "book category not shown");
    press(page, "editBook");
    form = dialog("bookTitle");
    require(control<QLineEdit>(form, "bookTitle")->text() == title, "book detail");
    fill(form, "bookPublisher", "山东大学出版社");
    capture(form, "edit_book");
    closeForm(form, "saveBookForm");
    select(page, title);
    press(page, "manageCopies");
    auto* copies = dialog("addCopies");
    require(ready(copies)->rowCount() == 1, "initial quantity");
    press(copies, "addCopies");
    form = dialog("quantity");
    number(form, "quantity", 2);
    fill(form, "shelfLocation", "三楼 · B-02");
    press(form, "previewBatch");
    capture(control<QPushButton>(form, "commitBatch")->window(), "quantity_preview");
    closeForm(form, "commitBatch");
    require(ready(copies)->rowCount() == 3, "quantity after batch");
    select(copies, "A-01");
    press(copies, "editCopy");
    form = dialog("shelfLocation");
    fill(form, "shelfLocation", "三楼 · A-03");
    closeForm(form, "saveBookForm");
    select(copies, "A-03");
    capture(copies, "copies");
    dismiss(copies);
    sync("make_csv");
    ready(page);
    press(page, "importCsv");
    form = dialog("csvPath");
    fill(form, "csvPath", QDir::toNativeSeparators(output_.filePath("copies.csv")));
    press(form, "previewBatch");
    control<QPushButton>(form, "commitBatch");
    require(control<QTableWidget>(form, "batchRows")->rowCount() == 3, "CSV preview rows");
    capture(form, "csv_preview");
    sync("preview");
    closeForm(form, "commitBatch");
    sync("imported");
    search(page, title, "searchButton");
    select(page, title);
    capture(work, "books");
    log("PASS category, title, initial copy, edit, empty state, quantity, location and CSV");
}

void Driver::readers(QWidget* work) {
    const auto group = options_["readerGroup"].toString();
    const auto name = options_["readerNumber"].toString();
    auto* page = go(work, 3);
    press(page, "addReaderCategory");
    auto* form = dialog("readerSave");
    fill(form, "categoryName", group);
    number(form, "maxBorrowCount", 2);
    number(form, "borrowPeriodDays", 21);
    closeForm(form, "readerSave");
    select(page, group);
    capture(work, "reader_categories");
    press(page, "addReaderCategory");
    form = dialog("readerSave");
    fill(form, "categoryName", group);
    press(form, "readerSave");
    wait([&] {
        auto* label = visible<QLabel>(form, "readerError");
        return label && (label->text().contains("重复") || label->text().contains("已存在")
                         || label->text().contains("已被") || label->text().contains("已使用"));
    }, "duplicate category feedback");
    capture(form, "duplicate");
    closeForm(form, "readerCancel");
    page = go(work, 4);
    choose(page, "categoryFilter", group);
    ready(page);
    press(page, "addReader");
    form = dialog("readerNumber");
    fill(form, "readerNumber", name);
    fill(form, "displayName", "程书宁");
    choose(form, "readerCategory", group);
    auto* active = control<QCheckBox>(form, "isActive");
    if (!active->isChecked()) { QTest::keyClick(active, Qt::Key_Space); }
    require(active->isChecked(), "new reader inactive");
    auto* input = control<QLineEdit>(form, "initialPassword");
    require(input->echoMode() == QLineEdit::Password, "unmasked initial credential");
    capture(form, "new_reader");
    enter(input, options_["created"].toString());
    closeForm(form, "readerSave");
    search(page, name, "readerSearch");
    select(page, name);
    require(match(ready(page), group) >= 0, "reader category not shown");
    capture(work, "readers");
    log("PASS duplicate feedback, reader rule and atomic enrollment");
}

void Driver::loans(QWidget* work) {
    const auto title = options_["title"].toString();
    const auto category = options_["bookGroup"].toString();
    for (int action = 0; action < 2; ++action) {
        const bool cancel = action == 1;
        auto* page = go(work, 1);
        choose(page, "loanCategory", category);
        ready(page);
        search(page, title, "searchLoans");
        select(page, title);
        require(ready(page)->rowCount() == 1 && match(ready(page), category) >= 0, "loan selector");
        if (!cancel) { capture(work, "catalog"); }
        press(page, "borrowBook");
        auto* form = dialog("loanConfirm");
        if (!cancel) { capture(form, "borrow"); }
        closeForm(form, "loanConfirm");
        sync(cancel ? "borrow_cancel" : "borrow_return");
        page = go(work, cancel ? 4 : 2);
        select(page, title);
        require(ready(page)->rowCount() == 1, "outstanding count");
        if (!cancel) { capture(work, "current"); }
        press(page, cancel ? "cancelLoan" : "returnLoan");
        form = dialog("loanConfirm");
        capture(form, cancel ? "cancel" : "return");
        closeForm(form, "loanConfirm");
        sync(cancel ? "cancelled" : "returned");
        require(ready(page)->rowCount() == 0, "outstanding count after close");
    }
    auto* history = go(work, 3);
    auto* table = ready(history);
    require(table->rowCount() == 2 && match(table, "已归还") >= 0 && match(table, "已撤销") >= 0,
            "terminal rows missing");
    select(history, title);
    capture(work, "history");
    press(history, "loanDetail");
    auto* details = dialog("loanDismiss");
    capture(details, "loan_details");
    closeForm(details, "loanDismiss");
    log("PASS reader search, two real loans, return, cancel, history and details");
}

void Driver::dropdowns(QWidget* work) {
    for (int id : {1, 3}) {
        auto* page = go(work, id);
        require(ready(page)->rowCount() == 20, "unexpected initial page size");
        press(page, "nextPage");
        ready(page);
        require(control<QLabel>(page, "pageNumber")->text().startsWith("2 / "), "next page");
        press(page, "previousPage");
        ready(page);
        require(control<QLabel>(page, "pageNumber")->text().startsWith("1 / "), "previous page");
        press(page, "refreshList");
        ready(page);
    }
    const auto group = options_["readerGroup"].toString();
    const auto category = options_["bookGroup"].toString();
    auto allRows = [&](QWidget* page, const QString& name, const QString& item, const QString& key) {
        auto* combo = choose(page, name, item);
        int choices = 0;
        for (int i = 0; i < combo->count(); ++i) { choices += combo->itemData(i).toInt() > 0; }
        require(choices > 100 && choices == options_[key].toInt(), "incomplete category list");
        log("PASS " + name + " full result=" + QString::number(choices));
    };
    auto* page = go(work, 2);
    allRows(page, "bookCategoryFilter", category, "booksTotal");
    ready(page);
    press(page, "addBook");
    auto* form = dialog("bookTitle");
    allRows(form, "bookCategory", category, "booksTotal");
    dismiss(form);
    page = go(work, 4);
    allRows(page, "categoryFilter", group, "readersTotal");
    ready(page);
    press(page, "addReader");
    form = dialog("readerNumber");
    allRows(form, "readerCategory", group, "readersTotal");
    dismiss(form);
    logout(work);
    work = signIn("0001", "reader", false);
    page = go(work, 1);
    allRows(page, "loanCategory", category, "booksTotal");
    logout(work);
}

void Driver::business() {
    auto* work = signIn("demo.admin", "admin", true);
    spacious(work);
    if (mode_ == "dropdowns") { dropdowns(work); return; }
    capture(work, "admin");
    log("BEGIN books");
    catalog(work);
    log("BEGIN readers");
    readers(work);
    logout(work);
    const auto name = options_["readerNumber"].toString();
    work = signIn(name, "created", false);
    spacious(work);
    capture(work, "reader");
    loans(work);
    logout(work);
    work = signIn("demo.admin", "admin", true);
    spacious(work);
    auto* history = go(work, 5);
    choose(history, "loanReader", name);
    choose(history, "loanBook", options_["title"].toString());
    press(history, "searchLoans");
    auto* table = ready(history);
    require(table->rowCount() == 2 && match(table, "已归还") >= 0 && match(table, "已撤销") >= 0,
            "admin loan history");
    select(history, options_["title"].toString());
    require(!visible<QPushButton>(history, "returnLoan") && !visible<QPushButton>(history, "cancelLoan"),
            "unexpected admin actions");
    capture(work, "admin_loans");
    press(history, "loanDetail");
    closeForm(dialog("loanDismiss"), "loanDismiss");
    log("PASS admin historical search and read-only detail");
    logout(work);
}
}  // namespace ui_test
