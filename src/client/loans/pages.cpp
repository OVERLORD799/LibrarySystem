#include "loans/pages.hpp"
#include "loans/loan_dialog.hpp"
#include "artwork.hpp"
#include "list_page.hpp"
#include <QCheckBox>
#include <QCompleter>
#include <QHash>
#include <QIntValidator>
#include <QSignalBlocker>
#include <QSet>
#include <QTimer>

namespace desktop::loans {
namespace {
const QString green = "#126850";
const QString brick = "#aa3b29";
const QString muted = "#65786f";

QComboBox* choice(const QString& name, const QString& label, bool searchable, QWidget* parent) {
    auto* box = new QComboBox(parent);
    box->setObjectName(name);
    box->setAccessibleName(label);
    box->setMinimumWidth(searchable ? 174 : 121);
    box->setSizeAdjustPolicy(QComboBox::AdjustToMinimumContentsLengthWithIcon);
    box->setMaxVisibleItems(12);
    box->addItem(label, 0);
    if (searchable) {
        box->setEditable(true);
        box->setInsertPolicy(QComboBox::NoInsert);
        box->lineEdit()->setClearButtonEnabled(true);
        box->lineEdit()->setPlaceholderText(label);
        box->lineEdit()->setStyleSheet("border: none; background: transparent; padding: 0;");
        box->completer()->setCaseSensitivity(Qt::CaseInsensitive);
        box->completer()->setFilterMode(Qt::MatchContains);
        box->completer()->setCompletionMode(QCompleter::PopupCompletion);
    }
    return box;
}

// 搜索框中未确认的字符不能沿用上次选择的 ID。唯一匹配可直接使用，重名时要求明确选择。
bool resolveChoice(QComboBox* box) {
    if (!box || !box->isEditable()) { return true; }
    // 用户明确选中时保留该项的主键，不按显示文字重新选择第一条。
    const int current = box->currentIndex();
    if (current >= 0 && box->currentText() == box->itemText(current)) { return true; }
    const auto text = box->currentText().trimmed();
    if (text.isEmpty() || text == box->itemText(0)) {
        box->setCurrentIndex(0);
        box->setEditText(box->itemText(0));
        return true;
    }
    int match = -1;
    for (int i = 1; i < box->count(); ++i) {
        if (!box->itemText(i).contains(text, Qt::CaseInsensitive)) { continue; }
        if (match >= 0) { return false; }
        match = i;
    }
    if (match < 0) { return false; }
    box->setCurrentIndex(match);
    box->setEditText(box->itemText(match));
    return true;
}

enum class Options { categories, books, readers };
bool fillChoices(QComboBox* box, const QJsonArray& rows, Options kind) {
    const auto initialLabel = box->itemText(0);
    const int previous = box->currentData().toInt();
    struct Option { int id; QString label; };
    QList<Option> options;
    QSet<int> ids;
    QHash<QString, int> occurrences;
    // 姓名、编号、书名或作者都可能包含分隔符。先统计整批文字，再给每一个重名项标注主键。
    for (const auto& item : rows) {
        const auto row = item.toObject();
        QString label;
        int id = 0;
        switch (kind) {
        case Options::categories:
            id = row.value("bookCategoryId").toInt();
            label = row.value("categoryName").toString();
            break;
        case Options::books:
            id = row.value("bookId").toInt();
            label = row.value("title").toString() + " · " + row.value("author").toString();
            if (const auto isbn = row.value("isbn").toString(); !isbn.isEmpty()) { label += " · " + isbn; }
            break;
        case Options::readers:
            id = row.value("readerId").toInt();
            label = row.value("displayName").toString() + " · " + row.value("readerNumber").toString();
            break;
        }
        if (id <= 0 || ids.contains(id) || label.trimmed().isEmpty()) { return false; }
        ids.insert(id);
        ++occurrences[label.trimmed().toCaseFolded()];
        options.append(Option{id, label});
    }

    const QSignalBlocker blocker(box);
    box->clear();
    box->addItem(initialLabel, 0);
    int popupWidth = 0;
    for (const auto& option : options) {
        auto label = option.label;
        if (occurrences.value(label.trimmed().toCaseFolded()) > 1) {
            const auto type = kind == Options::readers ? "读者" : kind == Options::books ? "书目" : "类别";
            const auto suffix = QString(" · %1 %2").arg(type).arg(option.id);
            // 原始业务文本恰好也以此后缀结尾时，不能产生新的同名项。
            do { label += suffix; } while (occurrences.contains(label.trimmed().toCaseFolded()));
            popupWidth = qMax(popupWidth, box->fontMetrics().horizontalAdvance(label) + 44);
        }
        box->addItem(label, option.id);
        box->setItemData(box->count() - 1, label.toHtmlEscaped(), Qt::ToolTipRole);
    }
    // 展开时尽量直接看清消歧标识。长标签保留完整悬浮提示，不挤占筛选栏。
    box->view()->setMinimumWidth(qMin(popupWidth, 480));
    const auto index = box->findData(previous);
    box->setCurrentIndex(qMax(0, index));
    if (kind == Options::categories) { box->setToolTip(box->currentText().toHtmlEscaped()); }
    box->setEnabled(true);
    // 原选择被删除时中止本次查询，避免将单项筛选悄然扩大为全部。
    return index >= 0;
}

class LoansPage final : public ListPage {
public:
    LoansPage(BusinessApi& api, View view, QWidget* parent)
        : ListPage(parent), api_(api, view), view_(view) {
        if (view_ == View::catalog) { setUpCatalog(); }
        else { setUpRecords(); }
        addFilterButton("查询", "searchLoans", [this] { refresh(); });
        addFilterButton("重置", "resetLoans", [this] {
            if (keyword_) { keyword_->clear(); }
            if (available_) { available_->setChecked(false); }
            if (copy_) { copy_->clear(); }
            for (auto* box : {bookOrCategory_, reader_, status_}) {
                if (!box) { continue; }
                box->setCurrentIndex(0);
                if (box->isEditable()) { box->setEditText(box->itemText(0)); }
            }
            refresh();
        });
        connect(table(), &QTableWidget::cellDoubleClicked, this, [this] {
            openRecord(view_ == View::catalog ? Action::inspectBook : Action::inspectLoan);
        });
        connect(this, &ListPage::reloadRequested, this, &LoansPage::reload);
        refresh();
    }

private:
    void addFilterButton(const QString& caption, const QString& name, std::function<void()> operation) {
        auto* button = new QPushButton(caption, this);
        button->setProperty("kind", "secondary");
        button->setObjectName(name);
        button->setCursor(Qt::PointingHandCursor);
        if (name == "searchLoans") { button->setIcon(glyph(Icon::search, green, 16)); }
        filters()->addWidget(button);
        connect(button, &QPushButton::clicked, this, std::move(operation));
    }

    void addOperation(const QString& caption, const QString& name, const QString& kind, Action operation) {
        auto* button = action(caption, name, kind, true);
        connect(button, &QPushButton::clicked, this, [this, operation] { openRecord(operation); });
    }

    void setUpCatalog() {
        setObjectName("loanCatalog");
        columns({"书名", "可借 / 馆藏", "作者", "图书类别", "出版社", "ISBN"},
                {0, 108, 118, 156, 143, 140});
        keyword_ = search("搜索书名、作者或 ISBN");
        bookOrCategory_ = choice("loanCategory", "全部类别", false, this);
        bookOrCategory_->setMinimumWidth(158);
        bookOrCategory_->setMaximumWidth(236);
        filters()->addWidget(bookOrCategory_, 1);
        connect(bookOrCategory_, &QComboBox::currentTextChanged, this, [this](const QString& name) {
            bookOrCategory_->setToolTip(name.toHtmlEscaped());
        });
        available_ = new QCheckBox("仅看可借", this);
        available_->setObjectName("availableOnly");
        filters()->addWidget(available_);
        addOperation("借阅此书", "borrowBook", "primary", Action::borrow);
        addOperation("书目详情", "bookDetail", "secondary", Action::inspectBook);
    }

    void setUpRecords() {
        const bool admin = view_ == View::admin;
        const bool history = view_ == View::history;
        setObjectName(admin ? "adminLoans" : history ? "loanHistory" :
                      view_ == View::current ? "currentLoans" : "loanClosing");
        if (admin) {
            reader_ = choice("loanReader", "全部读者", true, this);
            reader_->setToolTip("输入姓名或编号，选择匹配的读者");
            filters()->addWidget(reader_, 1);
        }
        bookOrCategory_ = choice("loanBook", "全部书目", true, this);
        bookOrCategory_->setToolTip("输入书名、作者或 ISBN，选择匹配的书目");
        filters()->addWidget(bookOrCategory_, 2);
        for (auto* box : {bookOrCategory_, reader_}) {
            if (box) {
                connect(box->lineEdit(), &QLineEdit::returnPressed, this, [this] {
                    QTimer::singleShot(0, this, [this] { refresh(); });
                });
            }
        }
        copy_ = new QLineEdit(this);
        copy_->setObjectName("loanCopy");
        copy_->setPlaceholderText("副本号");
        copy_->setAccessibleName("副本号");
        copy_->setClearButtonEnabled(true);
        copy_->setMaximumWidth(134);
        copy_->setMinimumWidth(105);
        copy_->setValidator(new QIntValidator(1, 2147483647, copy_));
        filters()->addWidget(copy_);
        connect(copy_, &QLineEdit::returnPressed, this, [this] { refresh(); });

        if (admin || history) {
            status_ = choice("loanStatus", "全部状态", false, this);
            status_->addItem("借阅中", "BORROWED");
            status_->addItem("已归还", "RETURNED");
            status_->addItem("已撤销", "CANCELLED");
            filters()->addWidget(status_);
            columns({"书名", admin ? "读者" : "副本号", "图书类别", "借出时类别", "借期", "借出日期", "应还日期", "状态"},
                    {0, admin ? 108 : 82, 156, 156, 66, 108, 108, 80});
        } else {
            const bool closing = view_ == View::closing;
            columns({"书名", "图书类别", "副本号", "借出时间", closing ? "撤销截止" : "借期", "应还时间", "状态"},
                    {0, 156, 82, 155, closing ? 158 : 82, 155, 85});
            addOperation("归还图书", "returnLoan", "primary", Action::returnBook);
            addOperation("撤销误借", "cancelLoan", "danger", Action::cancel);
        }
        addOperation("借阅明细", "loanDetail", "secondary", Action::inspectLoan);
    }

    void render(int row, const QJsonObject& record) {
        cell(row, 0, record.value("title").toString());
        if (view_ == View::catalog) {
            const int available = record.value("availableCopies").toInt();
            cell(row, 1, QString("%1 / %2").arg(available).arg(record.value("totalCopies").toInt()),
                 available > 0 ? green : muted);
            cell(row, 2, record.value("author").toString());
            cell(row, 3, record.value("categoryName").toString());
            cell(row, 4, record.value("publisher").toString("—"));
            cell(row, 5, record.value("isbn").toString("—"));
            return;
        }
        const auto category = record.value("bookCategoryName").toString();
        const auto copyId = QString::number(record.value("copyId").toInt());
        const auto days = QString("%1 天").arg(record.value("borrowPeriodDaysSnapshot").toInt());
        const auto borrowed = record.value("borrowedAt");
        const auto due = record.value("dueAt");
        const bool overdue = record.value("isOverdue").toBool();
        const auto status = record.value("status").toString();
        const auto color = overdue ? brick : status == "BORROWED" ? green : status == "CANCELLED" ? "#96631e" : muted;
        if (view_ == View::history || view_ == View::admin) {
            cell(row, 1, view_ == View::admin ? record.value("displayName").toString() : copyId);
            cell(row, 2, category);
            cell(row, 3, record.value("readerCategorySnapshot").toString());
            cell(row, 4, days);
            cell(row, 5, localDate(borrowed, "yyyy-MM-dd"));
            cell(row, 6, localDate(due, "yyyy-MM-dd"), overdue ? brick : QString{});
            cell(row, 7, statusText(record), color);
        } else {
            cell(row, 1, category);
            cell(row, 2, copyId);
            cell(row, 3, localDate(borrowed));
            cell(row, 4, view_ == View::closing ? localDate(borrowed, "MM-dd HH:mm:ss", 600) : days);
            cell(row, 5, localDate(due), overdue ? brick : QString{});
            cell(row, 6, statusText(record), color);
        }
    }

    void reload(int targetPage) {
        if (!resolveChoice(bookOrCategory_) || !resolveChoice(reader_)) {
            setBusy(false);
            notice("请从下拉列表中选择匹配的书目或读者。", true);
            return;
        }
        if (copy_ && !copy_->text().isEmpty() && copy_->text().toInt() <= 0) {
            setBusy(false);
            notice("副本号必须是正整数。", true);
            return;
        }
        // 首次进入和刷新时重新装入全部选项；翻页沿用已选 ID。
        if (choicesReady_ && targetPage != 1 && targetPage != page()) { requestRows(targetPage); return; }
        choicesReady_ = false;
        api_.choices(this, [this, targetPage](BusinessResult result) {
            if (!installOptions(bookOrCategory_, result, view_ == View::catalog ? Options::categories : Options::books)) {
                return;
            }
            if (!reader_) { requestRows(targetPage); return; }
            api_.readers(this, [this, targetPage](BusinessResult response) {
                if (installOptions(reader_, response, Options::readers)) { requestRows(targetPage); }
            });
        });
    }

    bool installOptions(QComboBox* box, const BusinessResult& result, Options kind) {
        if (result.ok() && fillChoices(box, result.data.value("items").toArray(), kind)) { return true; }
        box->setEnabled(false);
        present({0, {}, "CHOICES", result.ok() ? "筛选项已变化或格式异常，请刷新后重新选择。" : result.message});
        return false;
    }

    void requestRows(int targetPage) {
        choicesReady_ = true;
        auto params = query(targetPage);
        if (keyword_ && !keyword_->text().trimmed().isEmpty()) { params.insert("keyword", keyword_->text().trimmed()); }
        if (available_ && available_->isChecked()) { params.insert("availableOnly", "true"); }
        if (const int id = bookOrCategory_->currentData().toInt(); id > 0) {
            params.insert(view_ == View::catalog ? "bookCategoryId" : "bookId", QString::number(id));
        }
        if (reader_ && reader_->currentIndex() > 0) { params.insert("readerId", reader_->currentData().toString()); }
        if (status_ && status_->currentIndex() > 0) { params.insert("status", status_->currentData().toString()); }
        if (copy_ && !copy_->text().isEmpty()) { params.insert("copyId", QString::number(copy_->text().toInt())); }
        api_.list(this, std::move(params), [this](BusinessResult result) { present(result); });
    }

    void present(const BusinessResult& result) {
        const auto empty = view_ == View::catalog ? "没有符合条件的书目，请调整筛选条件。" :
                           view_ == View::current || view_ == View::closing ? "没有符合条件的在借图书。" :
                           "没有符合条件的借阅记录。";
        const bool shown = display(result, [this](int row, const QJsonObject& record) { render(row, record); }, empty);
        if (busy() || feedback_.isEmpty()) { return; } // 表格越过末页时会自动重查。
        if (shown) { notice(feedback_, feedbackError_); }
        else { notice(feedback_ + " 刷新列表失败，请重试。", true); }
        feedback_.clear();
    }

    void openRecord(Action operation) {
        if (busy() || selected().isEmpty()) { return; }
        const int id = selected().value(view_ == View::catalog ? "bookId" : "loanId").toInt();
        setBusy(true);
        notice({});
        api_.detail(this, id, [this, id, operation](BusinessResult result) {
            if (!isVisible()) { setBusy(false); return; }
            if (!result.ok()) {
                setBusy(false);
                notice(result.message, true);
                return;
            }
            if ((operation == Action::returnBook || operation == Action::cancel) &&
                result.data.value("status").toString() != "BORROWED") {
                afterWrite("此借阅已结束，请查看最新记录。", true);
                return;
            }
            auto* dialog = new LoanDialog(operation, result.data, this);
            connect(dialog, &QDialog::rejected, this, [this] {
                setBusy(false);
                if (!feedback_.isEmpty()) { refresh(page()); }
            });
            dialog->onConfirm([this, dialog, id, operation] {
                api_.submit(dialog, operation, id, [this, dialog, operation](BusinessResult reply) {
                    if (!reply.ok()) {
                        feedback_ = reply.message;
                        feedbackError_ = true;
                        dialog->showFailure(reply.message);
                        return;
                    }
                    dialog->accept();
                    auto message = QString("借阅成功，副本号 %1，请于 %2 前归还。")
                        .arg(reply.data.value("copyId").toInt()).arg(localDate(reply.data.value("dueAt")));
                    if (operation == Action::returnBook) { message = "归还成功，已释放原副本。"; }
                    if (operation == Action::cancel) { message = "已撤销误借，可在历史借阅中查看记录。"; }
                    afterWrite(message, false);
                });
            });
            dialog->open();
        });
    }

    void afterWrite(const QString& message, bool error) {
        feedback_ = message;
        feedbackError_ = error;
        setBusy(false);
        refresh(page());
    }

    LoanApi api_;
    View view_;
    QLineEdit* keyword_ = nullptr;
    QCheckBox* available_ = nullptr;
    QComboBox* bookOrCategory_ = nullptr;
    QComboBox* reader_ = nullptr;
    QComboBox* status_ = nullptr;
    QLineEdit* copy_ = nullptr;
    bool choicesReady_ = false;
    QString feedback_;
    bool feedbackError_ = false;
};
}  // namespace

QWidget* createPage(BusinessApi& api, int navId, QWidget* parent) {
    if (navId < static_cast<int>(View::catalog) || navId > static_cast<int>(View::admin)) { return nullptr; }
    return new LoansPage(api, static_cast<View>(navId), parent);
}
}  // namespace desktop::loans
