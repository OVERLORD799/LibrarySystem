#include "books/dialogs.hpp"
#include "ui_book_fields.h"
#include "ui_book_form.h"
#include <QCloseEvent>
#include <QRegularExpression>
#include <QScreen>
#include <QScrollArea>
#include <QStyle>

namespace desktop::books {
QSize dialogRoom(const QWidget* parent) {
    // QWidget 尺寸及 availableGeometry 都是逻辑像素，预留窗口边框、标题栏和桌面任务栏。
    const auto* owner = parent->window();
    const auto screen = owner->screen()->availableGeometry().size() - QSize(24, 44);
    return owner->size().boundedTo(screen);
}

SubmitDialog::SubmitDialog(QWidget* parent) : QDialog(parent) {
    setAttribute(Qt::WA_DeleteOnClose);
    setWindowFlag(Qt::WindowContextHelpButtonHint, false);
    setMaximumSize(dialogRoom(parent));
}
void SubmitDialog::reject() {
    if (!pending_) { QDialog::reject(); }
}
void SubmitDialog::closeEvent(QCloseEvent* event) {
    if (pending_) { event->ignore(); }
    else { QDialog::closeEvent(event); }
}
void SubmitDialog::showMessage(QLabel* label, const QString& text, bool error) {
    label->setText(text);
    label->setProperty("error", error);
    label->style()->unpolish(label);
    label->style()->polish(label);
    label->setVisible(!text.isEmpty());
}

namespace {
enum class Change { add, edit, remove };
class BookForm final : public SubmitDialog {
public:
    BookForm(BusinessApi& api, QWidget* parent, const QString& title, const QString& hint, Saved saved)
        : SubmitDialog(parent), api_(api), saved_(std::move(saved)) {
        ui.setupUi(this);
        if (maximumHeight() < 510) {
            ui.layout->setContentsMargins(18, 12, 18, 12);
            ui.layout->setSpacing(7);
        }
        setWindowTitle(title);
        ui.heading->setProperty("kind", "heading");
        ui.heading->setText(title);
        ui.hint->setProperty("kind", "hint");
        ui.hint->setText(hint);
        ui.hint->setToolTip(hint.toHtmlEscaped());
        ui.bookMessage->hide();
        ui.retryCategories->setProperty("kind", "secondary");
        ui.retryCategories->hide();
        ui.cancelBookForm->setProperty("kind", "secondary");
        connect(ui.cancelBookForm, &QPushButton::clicked, this, &BookForm::reject);
    }
    void message(const QString& text, bool error = true) { showMessage(ui.bookMessage, text, error); }
    void submit(Change change, const Target& target, const QJsonObject& body) {
        if (pending_) { return; }
        if (change == Change::add ? target.id != 0 : target.id <= 0) {
            return message("记录编号不正确，请关闭后重新查询。");
        }
        pending_ = true;
        ui.cancelBookForm->setEnabled(false);
        ui.saveBookForm->setEnabled(false);
        ui.editor->setEnabled(false);
        message("正在提交…", false);
        const auto complete = [this, change, target, body](const BusinessResult& result) {
            pending_ = false;
            ui.cancelBookForm->setEnabled(true);
            if (!result.ok()) {
                message(result.message);
                if (!result.status || result.code == "COMMIT_UNKNOWN" || result.code == "PROTOCOL") {
                    ui.cancelBookForm->setText("关闭");
                    return;
                }
                ui.saveBookForm->setEnabled(true);
                ui.editor->setEnabled(true);
                return;
            }
            const bool valid = change == Change::remove
                ? result.status == 200 && result.data.size() == 1 && result.data["ok"].toBool()
                : target.acceptsWrite(result.status, result.data, body);
            if (!valid) {
                ui.cancelBookForm->setText("关闭");
                message("提交结果异常，请关闭后查询核对，避免重复提交。");
                return;
            }
            saved_(result.data);
            accept();
        };
        const auto path = target.path();
        switch (change) {
        case Change::add: api_.post(this, path, body, complete); break;
        case Change::edit: api_.put(this, path, body, complete); break;
        case Change::remove: api_.remove(this, path, complete); break;
        }
    }
    Ui::BookForm ui;
private:
    BusinessApi& api_;
    Saved saved_;
};

QLineEdit* addTextField(BookForm* dialog, const QString& name, const QString& placeholder,
                        const QString& value) {
    auto* field = new QLineEdit(dialog->ui.editor);
    field->setObjectName(name);
    field->setPlaceholderText(placeholder);
    field->setText(value);
    field->setAccessibleName(placeholder);
    field->selectAll();
    dialog->ui.fields->addWidget(field);
    return field;
}

void loadChoices(BookForm* dialog, BusinessApi& api, QComboBox* options, int currentId) {
    dialog->ui.saveBookForm->setEnabled(false);
    dialog->ui.retryCategories->hide();
    dialog->message("正在加载图书类别…", false);
    options->clear();
    options->setEnabled(false);
    api.loadAll(dialog, "/api/book-categories", [dialog, options, currentId](const BusinessResult& result) {
        if (!result.ok()) {
            dialog->message(result.message);
            dialog->ui.retryCategories->show();
            return;
        }
        const auto values = result.data["items"].toArray();
        for (const auto& item : values) {
            const auto category = item.toObject();
            if (!validRecord(Resource::category, category)) {
                options->clear();
                dialog->message("类别数据格式异常，请重新加载。");
                dialog->ui.retryCategories->show();
                return;
            }
            const auto name = category["categoryName"].toString();
            options->addItem(name, category["bookCategoryId"].toInt());
            options->setItemData(options->count() - 1, name.toHtmlEscaped(), Qt::ToolTipRole);
        }
        if (options->count() == 0) {
            dialog->message("暂无类别，请先进入图书类别管理新增类别。");
            dialog->ui.retryCategories->show();
            return;
        }
        options->setEnabled(true);
        options->setCurrentIndex(currentId > 0 ? options->findData(currentId) : -1);
        dialog->ui.saveBookForm->setEnabled(true);
        dialog->message(currentId > 0 && options->currentIndex() < 0 ? "原类别已失效，请重新选择。" : "");
    });
}

QJsonValue optional(const QString& value) {
    return value.isEmpty() ? QJsonValue(QJsonValue::Null) : QJsonValue(value);
}
}  // namespace

void showCategoryForm(BusinessApi& api, QWidget* parent, const QJsonObject& row, Saved saved) {
    const auto target = row.isEmpty() ? Target{Resource::category} : Target::fromSelection(Resource::category, row);
    const int id = target.id;
    auto* dialog = new BookForm(api, parent, id ? "编辑图书类别" : "新增图书类别",
                                "类别名称不能重复，最长 60 个字符。", std::move(saved));
    dialog->setObjectName("bookCategoryDialog");
    auto* name = addTextField(dialog, "categoryName", "输入类别名称", row["categoryName"].toString());
    QObject::connect(dialog->ui.saveBookForm, &QPushButton::clicked, dialog, [dialog, name, target] {
        const auto value = name->text().trimmed();
        if (value.isEmpty() || value.size() > 60) {
            dialog->message("请填写类别名称，长度不得超过 60 个 UTF-16 码元。");
            name->setFocus();
            return;
        }
        dialog->submit(target.id ? Change::edit : Change::add, target, {{"categoryName", value}});
    });
    dialog->open();
    name->setFocus();
}

void showLocationForm(BusinessApi& api, QWidget* parent, const QJsonObject& row, Saved saved) {
    const auto target = Target::fromSelection(Resource::copy, row);
    auto* dialog = new BookForm(api, parent, "修改存放位置",
                                QString("副本 %1 的借阅状态和所属书目将保持不变。").arg(target.id),
                                std::move(saved));
    dialog->setObjectName("copyDialog");
    auto* location = addTextField(dialog, "shelfLocation", "输入存放位置", row["shelfLocation"].toString());
    QObject::connect(dialog->ui.saveBookForm, &QPushButton::clicked, dialog, [dialog, location, target] {
        const auto value = location->text();
        if (value.trimmed().isEmpty() || value.size() > 80) {
            dialog->message("请填写存放位置，长度不得超过 80 个 UTF-16 码元。");
            location->setFocus();
            return;
        }
        dialog->submit(Change::edit, target, {{"shelfLocation", value}});
    });
    dialog->open();
    location->setFocus();
}

void showDeleteForm(BusinessApi& api, QWidget* parent, const Target& target, const QString& description, Saved saved) {
    auto* dialog = new BookForm(api, parent, "确认删除", description, std::move(saved));
    dialog->ui.hint->setText(dialog->ui.hint->fontMetrics().elidedText(
        description.simplified(), Qt::ElideMiddle, 370));
    dialog->setObjectName("bookDeleteDialog");
    dialog->ui.editor->hide();
    dialog->ui.saveBookForm->setObjectName("confirmDelete");
    dialog->ui.saveBookForm->setText("确认删除");
    dialog->ui.saveBookForm->setProperty("kind", "danger");
    dialog->ui.saveBookForm->setAutoDefault(false);
    dialog->ui.saveBookForm->setDefault(false);
    dialog->ui.cancelBookForm->setDefault(true);
    QObject::connect(dialog->ui.saveBookForm, &QPushButton::clicked, dialog, [dialog, target] {
        dialog->submit(Change::remove, target, {});
    });
    dialog->open();
    dialog->ui.cancelBookForm->setFocus();
}

void showBookForm(BusinessApi& api, QWidget* parent, const QJsonObject& row, Saved saved) {
    const auto target = row.isEmpty() ? Target{Resource::book} : Target::fromSelection(Resource::book, row);
    const auto id = target.id;
    auto* dialog = new BookForm(api, parent, id ? "编辑图书" : "新增图书",
        id ? "修改书目信息。库存数量从馆藏副本自动统计。" :
             "首批入库为 0 时只建立书目，之后可在馆藏副本中增册。", std::move(saved));
    dialog->setObjectName("bookDialog");
    dialog->setMinimumWidth(510);
    Ui::BookFields fields;
    // 固定标题、反馈和提交栏，只让表单区域在小屏或放大字体时滚动。
    auto* scroll = new QScrollArea(dialog->ui.editor);
    scroll->setObjectName("bookFieldsScroll");
    scroll->setFrameShape(QFrame::NoFrame);
    scroll->setWidgetResizable(true);
    scroll->setMinimumHeight(104);
    scroll->setStyleSheet("QScrollArea#bookFieldsScroll, QWidget#BookFields { background: white; }");
    auto* form = new QWidget;
    fields.setupUi(form);
    QObject::connect(fields.bookCategory, &QComboBox::currentTextChanged, form,
        [combo = fields.bookCategory](const QString& name) { combo->setToolTip(name.toHtmlEscaped()); });
    fields.bookFields->setSizeConstraint(QLayout::SetMinimumSize);
    if (dialog->maximumHeight() < 510) { fields.bookFields->setVerticalSpacing(6); }
    scroll->setWidget(form);
    dialog->ui.fields->addWidget(scroll);
    dialog->resize(QSize(540, id ? 410 : 458).boundedTo(dialog->maximumSize()));
    fields.bookTitle->setText(row["title"].toString());
    fields.bookAuthor->setText(row["author"].toString());
    fields.bookPublisher->setText(row["publisher"].toString());
    fields.bookIsbn->setText(row["isbn"].toString());
    fields.bookCategory->setSizeAdjustPolicy(QComboBox::AdjustToMinimumContentsLengthWithIcon);
    if (id) { fields.bookFields->setRowVisible(fields.initialGroup, false); }
    QObject::connect(fields.initialQuantity, &QSpinBox::valueChanged, dialog,
                     [fields](int amount) { fields.initialLocation->setEnabled(amount > 0); });
    const auto load = [dialog, &api, combo = fields.bookCategory, currentId = row["bookCategoryId"].toInt()] {
        loadChoices(dialog, api, combo, currentId);
    };
    QObject::connect(dialog->ui.retryCategories, &QPushButton::clicked, dialog, load);
    QObject::connect(dialog->ui.saveBookForm, &QPushButton::clicked, dialog, [dialog, fields, target] {
        const auto title = fields.bookTitle->text().trimmed();
        const auto author = fields.bookAuthor->text().trimmed();
        const int categoryId = fields.bookCategory->currentData().toInt();
        const auto publisher = fields.bookPublisher->text().trimmed();
        const auto isbn = fields.bookIsbn->text().trimmed();
        static const QRegularExpression format(R"(\A(?:[0-9]{13}|[0-9]{9}[0-9X])\z)");
        if (title.isEmpty() || title.size() > 200) { return dialog->message("请填写书名，最长 200 个字符。"); }
        if (author.isEmpty() || author.size() > 120) { return dialog->message("请填写作者，最长 120 个字符。"); }
        if (!categoryId) { return dialog->message("请选择一个图书类别。"); }
        if (publisher.size() > 120) { return dialog->message("出版社名称最长 120 个字符。"); }
        if (!isbn.isEmpty() && !format.match(isbn).hasMatch()) {
            return dialog->message("ISBN 应为 13 位数字或 10 位书号，10 位书号末位可以是 X。");
        }
        QJsonObject body{{"title", title}, {"author", author}, {"bookCategoryId", categoryId},
                         {"publisher", optional(publisher)}, {"isbn", optional(isbn)}};
        if (!target.id && fields.initialQuantity->value() > 0) {
            const auto location = fields.initialLocation->text();
            if (location.trimmed().isEmpty() || location.size() > 80) {
                return dialog->message("请填写首批副本的存放位置，最长 80 个字符。");
            }
            body["initialCopies"] = QJsonObject{{"quantity", fields.initialQuantity->value()},
                                                  {"shelfLocation", location}};
        }
        dialog->submit(target.id ? Change::edit : Change::add, target, body);
    });
    load();
    dialog->open();
    fields.bookTitle->setFocus();
}
}  // namespace desktop::books
