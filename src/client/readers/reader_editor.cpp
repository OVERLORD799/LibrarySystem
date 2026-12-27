#include "readers/reader_editor.hpp"
#include "artwork.hpp"
#include "ui_reader_editor.h"
#include <QAction>
#include <QCloseEvent>

namespace desktop::readers {
namespace {
bool validName(const QString& text, int maxUnits) {
    return !text.trimmed().isEmpty() && text.size() <= maxUnits && text.isValidUtf16() && !text.contains(QChar::Null);
}
QString messageFor(const BusinessResult& result, Resource resource) {
    const bool category = resource == Resource::category;
    if (result.code == "DUPLICATE") { return category ? "已有同名读者类别，请更换名称。" : "读者编号已存在，请更换编号。"; }
    if (result.code == "IN_USE") {
        return category ? "仍有读者使用该类别，请先调整读者所属类别。" : "该读者已有借阅记录，不能删除。";
    }
    return result.message;
}
}  // namespace

QString endpoint(Resource resource, int id) {
    const QString base = resource == Resource::category ? "/api/reader-categories" : "/api/readers";
    return id == 0 ? base : base + "/" + QString::number(id);
}
QString idField(Resource resource) {
    return resource == Resource::category ? "readerCategoryId" : "readerId";
}

ReaderEditor::ReaderEditor(BusinessApi& api, Resource resource, Operation operation, int id, QWidget* parent)
    : QDialog(parent), api_(api), resource_(resource), operation_(operation), id_(id),
      ui_(std::make_unique<Ui::ReaderEditor>()) {
    ui_->setupUi(this);
    if (parent && parent->window()->height() < 510) {
        ui_->outerLayout->setContentsMargins(18, 12, 18, 12);
        ui_->outerLayout->setSpacing(8);
        ui_->readerForm->setVerticalSpacing(7);
    }
    setAttribute(Qt::WA_DeleteOnClose);
    setWindowIcon(QIcon(brand(36)));
    const bool category = resource == Resource::category;
    const bool create = operation == Operation::create;
    const bool remove = operation == Operation::remove;
    const QString target = category ? "读者类别" : "读者";
    setWindowTitle("图书管理系统 · " + target);
    setObjectName(remove ? "readerDeleteDialog" : category ? "readerCategoryDialog" : "readerDialog");
    ui_->readerHeading->setProperty("kind", "heading");
    ui_->readerHeading->setText((remove ? "删除" : create ? "新增" : "编辑") + target);
    ui_->readerHint->setProperty("kind", "hint");
    ui_->readerHint->setText(remove ? "正在核对所选记录…" :
        category ? "规则仅对后续借阅生效，已有借阅的应还日期保持不变。" :
        create ? "保存时同步开通读者账户，登录名与读者编号相同。" :
                 "更改编号后，读者需使用新编号和原密码重新登录。");
    ui_->maxBorrowCount->setButtonSymbols(QAbstractSpinBox::PlusMinus);
    ui_->borrowPeriodDays->setButtonSymbols(QAbstractSpinBox::PlusMinus);
    connect(ui_->readerCategory, &QComboBox::currentTextChanged, this, [this](const QString& name) {
        ui_->readerCategory->setToolTip(name.toHtmlEscaped());
    });
    ui_->readerForm->setRowVisible(ui_->categoryName, category);
    ui_->readerForm->setRowVisible(ui_->maxBorrowCount, category);
    ui_->readerForm->setRowVisible(ui_->borrowPeriodDays, category);
    ui_->readerForm->setRowVisible(ui_->readerNumber, !category);
    ui_->readerForm->setRowVisible(ui_->displayName, !category);
    ui_->readerForm->setRowVisible(ui_->readerCategory, !category);
    ui_->readerForm->setRowVisible(ui_->isActive, !category);
    ui_->readerForm->setRowVisible(ui_->initialPassword, !category && create);
    if (!category && create) {
        auto* eye = ui_->initialPassword->addAction(glyph(Icon::eye, "#52766d"), QLineEdit::TrailingPosition);
        eye->setCheckable(true);
        eye->setToolTip("显示密码");
        connect(eye, &QAction::toggled, this, [this, eye](bool visible) {
            ui_->initialPassword->setEchoMode(visible ? QLineEdit::Normal : QLineEdit::Password);
            eye->setIcon(glyph(visible ? Icon::hidden : Icon::eye, "#52766d"));
            eye->setToolTip(visible ? "隐藏密码" : "显示密码");
        });
    }
    ui_->readerFields->setVisible(!remove);
    ui_->readerError->setProperty("error", true);
    ui_->readerError->hide();
    ui_->readerRetry->hide();
    ui_->readerRetry->setProperty("kind", "secondary");
    ui_->readerCancel->setProperty("kind", "secondary");
    ui_->readerSave->setProperty("kind", remove ? "danger" : "primary");
    if (remove) { ui_->readerSave->setObjectName("readerConfirmDelete"); }
    saveLabel_ = remove ? "确认删除" : create && !category ? "保存并开户" : "保存";
    ui_->readerSave->setText(saveLabel_);
    for (auto* button : {ui_->readerCancel, ui_->readerRetry, ui_->readerSave}) {
        button->setCursor(Qt::PointingHandCursor);
        button->setAutoDefault(false);
    }
    (remove ? ui_->readerCancel : ui_->readerSave)->setDefault(true);
    connect(ui_->readerCancel, &QPushButton::clicked, this, &ReaderEditor::reject);
    connect(ui_->readerRetry, &QPushButton::clicked, this, &ReaderEditor::load);
    connect(ui_->readerSave, &QPushButton::clicked, this, &ReaderEditor::submit);
}
ReaderEditor::~ReaderEditor() = default;

void ReaderEditor::begin() {
    open();
    load();
}

void ReaderEditor::load() {
    ui_->readerRetry->hide();
    ui_->readerError->hide();
    ui_->readerFields->setEnabled(false);
    ui_->readerSave->setEnabled(false);
    ui_->readerSave->setText("加载中…");
    if (operation_ == Operation::create) { return populate({}); }
    api_.get(this, endpoint(resource_, id_), {}, [this](BusinessResult result) {
        if (!result.ok()) { return failed(result.message, true); }
        if (result.data.value(idField(resource_)).toInt() != id_) { return failed("所选记录已变化，请刷新。", true); }
        populate(result.data);
    });
}

void ReaderEditor::populate(const QJsonObject& row) {
    const auto ready = [this] {
        ui_->readerFields->setEnabled(true);
        ui_->readerSave->setText(saveLabel_);
        ui_->readerSave->setEnabled(true);
        if (operation_ == Operation::remove) { ui_->readerCancel->setFocus(); }
        else if (resource_ == Resource::category) { ui_->categoryName->setFocus(); }
        else { ui_->readerNumber->setFocus(); }
        adjustSize();
    };
    if (operation_ == Operation::remove) {
        const QString hint = resource_ == Resource::category
            ? "确认删除类别「" + row.value("categoryName").toString() + "」？有读者使用时将保留该类别。"
            : "确认删除「" + row.value("displayName").toString() + "」（" + row.value("readerNumber").toString()
                + "）及其登录账户？删除后将同时注销该账户的所有会话。";
        ui_->readerHint->setText(hint);
        return ready();
    }
    if (resource_ == Resource::category) {
        ui_->categoryName->setText(row.value("categoryName").toString());
        ui_->maxBorrowCount->setValue(row.value("maxBorrowCount").toInt(5));
        ui_->borrowPeriodDays->setValue(row.value("borrowPeriodDays").toInt(30));
        return ready();
    }
    ui_->readerNumber->setText(row.value("readerNumber").toString());
    ui_->displayName->setText(row.value("displayName").toString());
    ui_->isActive->setChecked(row.value("isActive").toBool(true));
    // 每次打开都重新读取所有页，保持下拉选项与当前数据库一致。
    api_.loadAll(this, endpoint(Resource::category), [this, row, ready](BusinessResult result) {
        if (!result.ok()) { return failed(result.message, true); }
        auto* categories = ui_->readerCategory;
        categories->clear();
        for (const auto& item : result.data.value("items").toArray()) {
            const auto category = item.toObject();
            const auto name = category.value("categoryName").toString();
            const auto id = category.value("readerCategoryId").toInt();
            if (id <= 0 || name.isEmpty()) { return failed("类别数据异常，请重新加载。", true); }
            categories->addItem(name, id);
            categories->setItemData(categories->count() - 1, name.toHtmlEscaped(), Qt::ToolTipRole);
        }
        if (categories->count() == 0) { return failed("请先在读者类别管理中新增类别。", true); }
        const int index = categories->findData(row.value("readerCategoryId").toInt());
        if (operation_ == Operation::edit && index < 0) { return failed("当前类别已变化，请重新加载。", true); }
        categories->setCurrentIndex(index);
        ready();
    });
}

void ReaderEditor::failed(const QString& message, bool retry) {
    ui_->readerSave->setText(saveLabel_);
    ui_->readerError->setText(message);
    ui_->readerError->show();
    ui_->readerRetry->setVisible(retry);
    adjustSize();
}

bool ReaderEditor::collect(QJsonObject& body) {
    if (operation_ == Operation::remove) { return true; }
    const auto invalid = [this](QWidget* field, const QString& reason) {
        failed(reason);
        field->setFocus();
        return false;
    };
    if (resource_ == Resource::category) {
        const auto name = ui_->categoryName->text().trimmed();
        if (!validName(name, 60)) { return invalid(ui_->categoryName, "请输入类别名称，长度不超过 60 个字符。"); }
        body = {{"categoryName", name}, {"maxBorrowCount", ui_->maxBorrowCount->value()},
                {"borrowPeriodDays", ui_->borrowPeriodDays->value()}};
        return true;
    }

    const auto number = ui_->readerNumber->text();
    const auto name = ui_->displayName->text().trimmed();
    const auto category = ui_->readerCategory->currentData().toInt();
    if (!validName(number, 32)) { return invalid(ui_->readerNumber, "请输入读者编号，长度不超过 32 个字符。"); }
    if (!validName(name, 80)) { return invalid(ui_->displayName, "请输入姓名，长度不超过 80 个字符。"); }
    if (category <= 0) { return invalid(ui_->readerCategory, "请选择读者类别。"); }
    body = {{"readerNumber", number}, {"displayName", name}, {"readerCategoryId", category},
            {"isActive", ui_->isActive->isChecked()}};
    if (operation_ == Operation::create) {
        if (ui_->initialPassword->text().isEmpty()) { return invalid(ui_->initialPassword, "请为读者设置初始密码。"); }
        body.insert("initialPassword", ui_->initialPassword->text());
        ui_->initialPassword->setText({});
        for (auto* action : ui_->initialPassword->actions()) { action->setChecked(false); }
    }
    return true;
}

void ReaderEditor::submit() {
    if (!ui_->readerSave->isEnabled() || saving_) { return; }
    QJsonObject body;
    if (!collect(body)) { return; }

    saving_ = true;
    ui_->readerFields->setEnabled(false);
    ui_->readerCancel->setEnabled(false);
    ui_->readerSave->setEnabled(false);
    ui_->readerSave->setText("处理中…");
    ui_->readerError->hide();
    ui_->readerRetry->hide();
    const auto path = endpoint(resource_, id_);
    auto done = [this](BusinessResult result) { completed(std::move(result)); };
    switch (operation_) {
    case Operation::create: api_.post(this, path, body, done); break;
    case Operation::edit: api_.put(this, path, body, done); break;
    case Operation::remove: api_.remove(this, path, done); break;
    }
}

void ReaderEditor::completed(BusinessResult result) {
    saving_ = false;
    ui_->readerCancel->setEnabled(true);
    if (result.ok()) {
        const int id = result.data.value(idField(resource_)).toInt();
        const bool valid = operation_ == Operation::create ? result.status == 201 && id > 0 :
            operation_ == Operation::edit ? result.status == 200 && id == id_ :
            result.status == 200 && result.data.value("ok").toBool();
        if (valid) {
            saved_ = std::move(result.data);
            accept();
            return;
        }
        result.code = "PROTOCOL";
        result.message = "服务返回的数据异常，请刷新核对结果。";
    }
    // 请求可能已提交时先退回列表核对，不能直接重放同一写入。
    needsRefresh_ = result.code == "COMMIT_UNKNOWN" || result.code == "TIMEOUT" ||
                    result.code == "OFFLINE" || result.code == "PROTOCOL";
    const bool reload = result.code == "NOT_FOUND";
    if (needsRefresh_) { ui_->readerCancel->setText("关闭并刷新"); }
    ui_->readerFields->setEnabled(!needsRefresh_ && !reload);
    ui_->readerSave->setEnabled(!needsRefresh_ && !reload && result.code != "IN_USE");
    failed(messageFor(result, resource_), reload);
}

void ReaderEditor::reject() {
    if (saving_) { return; }
    ui_->initialPassword->setText({});
    QDialog::reject();
}
void ReaderEditor::closeEvent(QCloseEvent* event) {
    if (saving_) { event->ignore(); return; }
    QDialog::closeEvent(event);
}
}  // namespace desktop::readers
