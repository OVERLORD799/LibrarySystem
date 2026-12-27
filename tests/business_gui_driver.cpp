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
#include <QStyleOptionComboBox>
#include <QStyle>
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
void checkCategory(QComboBox* combo, const QString& text) {
    QStyleOptionComboBox options;
    options.initFrom(combo);
    const auto field = combo->style()->subControlRect(QStyle::CC_ComboBox, &options,
                                                    QStyle::SC_ComboBoxEditField, combo);
    require(combo->currentText() == text && combo->toolTip() == text.toHtmlEscaped() &&
            combo->itemData(combo->currentIndex(), Qt::ToolTipRole) == text.toHtmlEscaped() &&
            combo->fontMetrics().horizontalAdvance(text) + 4 <= field.width(), "category label clipped");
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
void confirmTwice(QWidget* form) {
    const QPointer<QWidget> guard(form);
    auto* confirm = control<QPushButton>(form, "loanConfirm");
    int submissions = 0;
    const auto watch = QObject::connect(confirm, &QPushButton::clicked, [&] { ++submissions; });
    click(confirm);
    require(guard && !confirm->isEnabled() && !child<QPushButton>(form, "loanDismiss")->isEnabled(),
            "submit not locked");
    QTest::mouseClick(confirm, Qt::LeftButton);
    QObject::disconnect(watch);
    require(submissions == 1, "repeat confirmation");
    wait([&] { return !guard || !guard->isVisible(); }, "pending loan submission");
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
    checkCategory(choose(page, "bookCategoryFilter", category), category);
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
    control<QPushButton>(form, "saveBookForm");
    require(control<QComboBox>(form, "bookCategory")->currentText() == category, "saved category not loaded");
    fill(form, "bookPublisher", "山东大学出版社");
    capture(form, "edit_book");
    closeForm(form, "saveBookForm");
    select(page, title);
    press(page, "manageCopies");
    auto* copies = dialog("addCopies");
    require(ready(copies)->rowCount() == 1, "initial quantity");
    for (const int count : {1, 20}) {
        press(copies, "addCopies");
        form = dialog("quantity");
        number(form, "quantity", count);
        fill(form, "shelfLocation", count == 1 ? "三楼 · B-02" : "三楼 · B-04");
        press(form, "previewBatch");
        control<QPushButton>(form, "commitBatch");
        sync(count == 1 ? "single_preview" : "twenty_preview");
        if (count == 20) { capture(form, "quantity_preview"); }
        closeForm(form, "commitBatch");
        sync(count == 1 ? "single" : "twenty");
        require(ready(copies)->rowCount() == (count == 1 ? 2 : 20), "paginated quantity after batch");
    }
    const auto firstCopy = ready(copies)->item(0, 0)->text();
    press(copies, "nextPage");
    require(ready(copies)->rowCount() == 2 && ready(copies)->item(0, 0)->text() != firstCopy &&
            child<QLabel>(copies, "pageNumber")->text() == "2 / 2", "last two copies");
    press(copies, "previousPage");
    require(ready(copies)->rowCount() == 20 && ready(copies)->item(0, 0)->text() == firstCopy,
            "first copy on return");
    choose(copies, "pageSize", "50 ");
    require(ready(copies)->rowCount() == 22, "copy page size change");
    auto* status = control<QComboBox>(copies, "copyStatusFilter");
    QTest::keyClick(status, Qt::Key_End);
    require(ready(copies)->rowCount() == 0 && status->currentText() == "已借出", "borrowed filter");
    QTest::keyClick(status, Qt::Key_Home);
    require(ready(copies)->rowCount() == 22 && status->currentText() == "全部状态", "reset copy status");
    log("PASS stock paging 20 + 2, previous, page size 50, borrowed 0 and all 22");
    select(copies, "A-01");
    press(copies, "editCopy");
    form = dialog("shelfLocation");
    fill(form, "shelfLocation", "三楼 · A-03");
    closeForm(form, "saveBookForm");
    select(copies, "A-03");
    capture(copies, "copies");
    select(copies, "B-02");
    press(copies, "deleteCopy");
    closeForm(dialog("confirmDelete"), "confirmDelete");
    require(match(ready(copies), "B-02") < 0, "copy not deleted");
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
    ready(page);
    press(page, "importCsv");
    form = dialog("csvPath");
    fill(form, "csvPath", QDir::toNativeSeparators(output_.filePath("invalid.csv")));
    press(form, "previewBatch");
    wait([&] {
        const auto* message = visible<QLabel>(form, "batchMessage");
        return message && message->text().contains("第 3 行") && message->property("error").toBool();
    }, "invalid CSV source line");
    require(!child<QPushButton>(form, "commitBatch")->isEnabled(), "invalid CSV can be committed");
    capture(form, "csv_error");
    fill(form, "csvPath", QDir::toNativeSeparators(output_.filePath("thousand.csv")));
    press(form, "previewBatch");
    control<QPushButton>(form, "commitBatch");
    require(control<QTableWidget>(form, "batchRows")->rowCount() == 2, "large CSV preview");
    capture(form, "csv_thousand");
    sync("bulk_preview");
    closeForm(form, "commitBatch");
    sync("bulk_imported");
    search(page, title, "searchButton");
    select(page, title);
    capture(work, "books");
    log("PASS UI-03/04 initial copy, preview 1/20, delete, quoted CSV, input line and 600+400");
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
        return label && (label->text().contains("已有同名读者类别") || label->text().contains("已存在")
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

void Driver::maintenance(QWidget* work) {
    const auto topic = "书目校订 · " + options_["tag"].toString();
    const auto group = "短期访问 · " + options_["tag"].toString();
    const auto name = "临时书目 · " + options_["tag"].toString();
    const auto numberA = "01" + options_["readerNumber"].toString();
    const auto numberB = "02" + options_["readerNumber"].toString();
    log("BEGIN UI-02 complete administration cycle");
    auto* page = go(work, 1);
    press(page, "addBookCategory");
    auto* form = dialog("categoryName");
    fill(form, "categoryName", topic + "初稿");
    closeForm(form, "saveBookForm");
    select(page, topic);
    press(page, "editBookCategory");
    form = dialog("categoryName");
    fill(form, "categoryName", topic);
    closeForm(form, "saveBookForm");
    select(page, topic);

    page = go(work, 2);
    press(page, "addBook");
    form = dialog("bookTitle");
    fill(form, "bookTitle", name);
    fill(form, "bookAuthor", "林知行");
    choose(form, "bookCategory", topic);
    number(form, "initialQuantity", 0);
    closeForm(form, "saveBookForm");
    select(page, name);
    require(match(ready(page), topic) >= 0, "new book dynamic category");
    press(page, "editBook");
    form = dialog("bookTitle");
    control<QPushButton>(form, "saveBookForm");
    require(control<QComboBox>(form, "bookCategory")->currentText() == topic, "edit book original category");
    choose(form, "bookCategory", options_["bookGroup"].toString());
    fill(form, "bookAuthor", "王文远");
    closeForm(form, "saveBookForm");
    select(page, name);
    require(match(ready(page), "王文远") >= 0 &&
            match(ready(page), options_["bookGroup"].toString()) >= 0, "changed author and category");

    page = go(work, 3);
    press(page, "addReaderCategory");
    form = dialog("categoryName");
    fill(form, "categoryName", group + "初稿");
    closeForm(form, "readerSave");
    select(page, group);
    press(page, "editReaderCategory");
    form = dialog("categoryName");
    fill(form, "categoryName", group);
    number(form, "maxBorrowCount", 1);
    number(form, "borrowPeriodDays", 8);
    closeForm(form, "readerSave");
    search(page, group, "readerSearch");
    select(page, group);

    page = go(work, 4);
    press(page, "addReader");
    form = dialog("readerNumber");
    fill(form, "readerNumber", numberA);
    fill(form, "displayName", "王群");
    choose(form, "readerCategory", group);
    fill(form, "initialPassword", options_["created"].toString());
    closeForm(form, "readerSave");
    select(page, numberA);
    require(match(ready(page), group) >= 0, "new reader category");
    sync("scratch_created");
    press(page, "editReader");
    form = dialog("readerNumber");
    control<QPushButton>(form, "readerSave");
    require(control<QComboBox>(form, "readerCategory")->currentText() == group, "edit reader category");
    fill(form, "readerNumber", numberB);
    fill(form, "displayName", "王群芳");
    choose(form, "readerCategory", options_["readerGroup"].toString());
    auto* active = control<QCheckBox>(form, "isActive");
    require(active->isChecked(), "default eligibility");
    QTest::keyClick(active, Qt::Key_Space);
    closeForm(form, "readerSave");
    search(page, numberB, "readerSearch");
    select(page, numberB);
    require(match(ready(page), "王群芳") >= 0 &&
            match(ready(page), options_["readerGroup"].toString()) >= 0, "edited reader");
    sync("scratch_changed");
    capture(work, "reader_inactive");
    press(page, "deleteReader");
    closeForm(dialog("readerConfirmDelete"), "readerCancel");
    log("PASS cancel delete, immediately retry same reader");
    select(page, numberB);
    press(page, "deleteReader");
    closeForm(dialog("readerConfirmDelete"), "readerConfirmDelete");
    require(ready(page)->rowCount() == 0, "reader delete");

    page = go(work, 3);
    search(page, group, "readerSearch");
    select(page, group);
    press(page, "deleteReaderCategory");
    closeForm(dialog("readerConfirmDelete"), "readerConfirmDelete");
    require(ready(page)->rowCount() == 0, "reader category delete");

    page = go(work, 2);
    search(page, name, "searchButton");
    select(page, name);
    press(page, "deleteBook");
    closeForm(dialog("confirmDelete"), "cancelBookForm");
    select(page, name);
    press(page, "deleteBook");
    closeForm(dialog("confirmDelete"), "confirmDelete");
    require(ready(page)->rowCount() == 0, "book delete");
    page = go(work, 1);
    search(page, topic, "searchButton");
    select(page, topic);
    press(page, "deleteBookCategory");
    closeForm(dialog("confirmDelete"), "confirmDelete");
    require(ready(page)->rowCount() == 0, "book category delete");
    sync("scratch_deleted");
    log("PASS UI-02 four complete CRUD cycles including category changes, renumber and confirmation");
}

void Driver::compactDialogs(QWidget* work) {
    const auto first = [](QWidget* page) {
        auto* table = ready(page);
        require(table->rowCount() && table->item(0, 0), "empty compact test fixture");
        select(page, table->item(0, 0)->text());
    };
    auto* page = go(work, 2);
    first(page);
    press(page, "manageCopies");
    auto* copies = dialog("addCopies");
    ready(copies);
    fit(copies);
    capture(copies, "compact_copies");
    press(copies, "addCopies");
    auto* form = dialog("quantity");
    fit(form);
    closeForm(form, "cancelBatch");
    dismiss(copies);
    press(page, "importCsv");
    form = dialog("csvPath");
    fit(form);
    capture(form, "compact_csv");
    auto* pathInput = control<QLineEdit>(form, "csvPath");
    const auto longPath = QString("读者资料与馆藏/").repeated(16) + "文学&史学.csv";
    pathInput->setText(longPath);
    require(pathInput->fontMetrics().horizontalAdvance(longPath) > pathInput->width()
                && pathInput->toolTip() == "<p>" + longPath.toHtmlEscaped() + "</p>", "full CSV path hint");
    pathInput->clear();
    require(pathInput->toolTip().isEmpty(), "stale CSV path hint");
    log("PASS full CSV path hint and clearing after long input");
    closeForm(form, "cancelBatch");
    press(page, "addBook");
    form = dialog("bookTitle");
    press(form, "saveBookForm");
    require(!control<QLabel>(form, "bookMessage")->text().isEmpty(), "missing book field error");
    fit(form);
    capture(form, "compact_book");
    closeForm(form, "cancelBookForm");
    for (const int id : {3, 4}) {
        page = go(work, id);
        press(page, id == 3 ? "addReaderCategory" : "addReader");
        form = dialog("readerSave");
        press(form, "readerSave");
        require(!control<QLabel>(form, "readerError")->text().isEmpty(), "missing reader field error");
        fit(form);
        capture(form, id == 3 ? "compact_rule" : "compact_reader");
        closeForm(form, "readerCancel");
    }
    page = go(work, 5);
    first(page);
    press(page, "loanDetail");
    form = dialog("loanDismiss");
    fit(form);
    capture(form, "compact_loan");
    closeForm(form, "loanDismiss");
    log("PASS compact dialogs for copies, quantity, CSV, books, readers, rules and loans");
}

void Driver::transitions() {
    auto* work = signIn("demo.admin", "admin", true);
    press(work, "nav2");
    auto* current = child<QStackedWidget>(work, "pages")->currentWidget();
    wait([&] {
        auto* alert = visible<QLabel>(current, "listNotice");
        return alert && alert->text().contains("列表已变化");
    }, "inconsistent total not detected");
    require(!visible<QComboBox>(current, "bookCategoryFilter")->isEnabled() &&
            child<QTableWidget>(current, "records")->rowCount() == 0, "partial options exposed");
    capture(work, "page_changed");
    press(current, "refreshList");
    ready(current);
    require(control<QComboBox>(current, "bookCategoryFilter")->count() == 1 + options_["afterTotal"].toInt(),
            "fresh options after retry");
    log("PASS REV-03 concurrent deletion reported, retry matches fresh SQL count");
    press(work, "nav4");
    const QPointer<QWidget> retired = child<QStackedWidget>(work, "pages")->currentWidget();
    sync("held");
    require(!child<QPushButton>(retired, "refreshList")->isEnabled(), "request not busy");
    logout(work);
    require(!retired, "retired page retained");
    work = signIn("0001", "reader", false);
    auto* reader = go(work, 1);
    const int before = ready(reader)->rowCount();
    sync("release");
    QTest::qWait(240);
    require(window("WorkspaceWindow") == work && !login_->isVisible() && before > 0 &&
            child<QLabel>(work, "accountName")->text() == "0001" &&
            child<QLabel>(work, "roleTag")->text() == "读者" &&
            child<QLabel>(work, "pageTitle")->text() == "图书查询与借阅" &&
            ready(reader)->rowCount() == before && !visible<QPushButton>(work, "addReader"), "stale data");
    log("PASS E2E-H retired real admin response released after reader login");
    logout(work);
}

void Driver::loans(QWidget* work) {
    const auto title = options_["title"].toString();
    const auto category = options_["bookGroup"].toString();
    for (int action = 0; action < 2; ++action) {
        const bool cancel = action == 1;
        auto* page = go(work, 1);
        checkCategory(choose(page, "loanCategory", category), category);
        ready(page);
        auto* available = control<QCheckBox>(page, "availableOnly");
        QTest::keyClick(available, Qt::Key_Space);
        ready(page);
        require(available->isChecked(), "available-only filter");
        search(page, title, "searchLoans");
        select(page, title);
        require(ready(page)->rowCount() == 1 && match(ready(page), category) >= 0, "loan selector");
        if (!cancel) { capture(work, "catalog"); }
        press(page, "borrowBook");
        auto* form = dialog("loanConfirm");
        if (!cancel) { capture(form, "borrow"); }
        confirmTwice(form);
        sync(cancel ? "borrow_cancel" : "borrow_return");
        page = go(work, cancel ? 4 : 2);
        select(page, title);
        require(ready(page)->rowCount() == 1, "outstanding count");
        if (!cancel) { capture(work, "current"); }
        press(page, cancel ? "cancelLoan" : "returnLoan");
        form = dialog("loanConfirm");
        capture(form, cancel ? "cancel" : "return");
        confirmTwice(form);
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
    log("PASS reader search, two real loans, return, cancel, duplicate clicks blocked, history and details");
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
    auto inspectEditor = [&](QWidget* list, const QString& edit, const QString& field, const QString& combo,
                             const QString& choice, const QString& key) {
        auto* table = ready(list);
        require(table->rowCount() && table->item(0, 0), "empty edit fixture");
        const auto first = table->item(0, 0)->text();
        select(list, first);
        press(list, edit);
        auto* editor = dialog(field);
        auto* selectBox = control<QComboBox>(editor, combo);
        const auto original = selectBox->currentData().toInt();
        require(original > 0, "missing original category");
        allRows(editor, combo, choice, key);
        require(selectBox->currentData().toInt() != original, "unchanged editor category");
        dismiss(editor);
        select(list, first);
        press(list, edit);
        editor = dialog(field);
        require(control<QComboBox>(editor, combo)->currentData().toInt() == original, "discarded category saved");
        dismiss(editor);
        log("PASS " + edit + " full options and unchanged selection after cancel");
    };
    inspectEditor(page, "editBook", "bookTitle", "bookCategory", category, "booksTotal");
    allRows(page, "bookCategoryFilter", category, "booksTotal");
    ready(page);
    press(page, "addBook");
    auto* form = dialog("bookTitle");
    allRows(form, "bookCategory", category, "booksTotal");
    dismiss(form);
    page = go(work, 4);
    inspectEditor(page, "editReader", "readerNumber", "readerCategory", group, "readersTotal");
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
    maintenance(work);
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
    sync("identical");
    history = go(work, 5);
    auto* combo = control<QComboBox>(history, "loanReader");
    const auto common = options_["ambiguous"].toString();
    const auto matches = combo->model()->match(combo->model()->index(0, 0), Qt::DisplayRole, common, -1,
                                                Qt::MatchStartsWith);
    require(matches.size() == 2, "missing two equivalent labels");
    const int first = matches[0].row(), second = matches[1].row();
    require(combo->itemText(first) != combo->itemText(second), "ambiguous reader labels");
    const int secondId = combo->itemData(second).toInt();
    combo->setCurrentIndex(second);
    press(history, "searchLoans");
    auto* filtered = ready(history);
    require(combo->currentData().toInt() == secondId && filtered->rowCount() == 1 &&
            match(filtered, options_["title"].toString()) == 0, "wrong reader with same display text");
    press(history, "refreshList");
    require(ready(history)->rowCount() == 1 && combo->currentData().toInt() == secondId, "reader filter reset");
    combo->setEditText(common);
    press(history, "searchLoans");
    wait([&] {
        auto* error = visible<QLabel>(history, "listNotice");
        return error && error->text().contains("选择匹配");
    }, "ambiguous reader text not refused");
    log("PASS REV-01 distinct labels, second ID retained, ambiguous input refused");
    logout(work);
}
}  // namespace ui_test
