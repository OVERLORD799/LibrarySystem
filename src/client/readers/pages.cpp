#include "readers/pages.hpp"
#include "readers/reader_editor.hpp"
#include "artwork.hpp"
#include "list_page.hpp"

namespace desktop::readers {
namespace {
class ReaderPage final : public ListPage {
public:
    ReaderPage(BusinessApi& api, Resource resource, QWidget* parent)
        : ListPage(parent), api_(api), resource_(resource) {
        const bool category = resource_ == Resource::category;
        setObjectName(category ? "readerCategoriesPage" : "readersPage");
        search_ = search(category ? "搜索类别名称" : "读者编号或姓名");
        if (category) {
            columns({"类别名称", "借阅上限", "借阅期限"}, {0, 162, 162});
        } else {
            columns({"读者编号 / 登录名", "姓名", "读者类别", "借阅资格"}, {192, 0, 0, 122});
            categoryFilter_ = new QComboBox(this);
            categoryFilter_->setObjectName("categoryFilter");
            categoryFilter_->setAccessibleName("读者类别");
            categoryFilter_->setSizeAdjustPolicy(QComboBox::AdjustToMinimumContentsLengthWithIcon);
            categoryFilter_->setMinimumContentsLength(4);
            categoryFilter_->setMaximumWidth(230);
            search_->setMinimumWidth(126);
            // 兼顾下拉箭头和紧凑工作区。两组四字选项留出完整的文字宽度。
            filters()->setSpacing(6);
            categoryFilter_->setMinimumWidth(106);
            connect(categoryFilter_, &QComboBox::currentTextChanged, this, [this](const QString& name) {
                categoryFilter_->setToolTip(name.toHtmlEscaped());
            });
            categoryFilter_->addItem("全部类别", 0);
            filters()->addWidget(categoryFilter_, 1);
            activeFilter_ = new QComboBox(this);
            activeFilter_->setObjectName("activeFilter");
            activeFilter_->setMinimumWidth(106);
            activeFilter_->setAccessibleName("借阅资格");
            activeFilter_->addItem("全部资格", "");
            activeFilter_->addItem("允许新借", "true");
            activeFilter_->addItem("暂停新借", "false");
            filters()->addWidget(activeFilter_);
            for (auto* combo : {categoryFilter_, activeFilter_}) {
                connect(combo, &QComboBox::activated, this, [this] { refresh(); });
            }
        }

        auto* find = filterButton("查询", "readerSearch");
        find->setIcon(glyph(Icon::search, "#186753", 16));
        connect(find, &QPushButton::clicked, this, [this] { refresh(); });
        connect(filterButton("重置", "readerReset"), &QPushButton::clicked, this, [this] {
            resetFilters();
            refresh();
        });
        const QString suffix = category ? "ReaderCategory" : "Reader";
        add_ = action(category ? "新增类别" : "新增读者", "add" + suffix, "primary");
        auto* edit = action("编辑", "edit" + suffix, "secondary", true);
        auto* remove = action("删除", "delete" + suffix, "danger", true);
        connect(add_, &QPushButton::clicked, this, [this] { openEditor(Operation::create); });
        connect(edit, &QPushButton::clicked, this, [this] { openEditor(Operation::edit); });
        connect(remove, &QPushButton::clicked, this, [this] { openEditor(Operation::remove); });
        connect(table(), &QTableWidget::cellDoubleClicked, this, [this] { openEditor(Operation::edit); });
        connect(this, &ListPage::reloadRequested, this, &ReaderPage::reload);
        refresh();
    }

private:
    QPushButton* filterButton(const QString& text, const QString& name) {
        auto* button = new QPushButton(text, this);
        button->setObjectName(name);
        button->setProperty("kind", "secondary");
        button->setCursor(Qt::PointingHandCursor);
        filters()->addWidget(button);
        return button;
    }

    void resetFilters() {
        search_->clear();
        if (categoryFilter_) {
            categoryFilter_->setCurrentIndex(0);
            activeFilter_->setCurrentIndex(0);
        }
    }

    void reload(int targetPage) {
        if (resource_ == Resource::category) { return list(targetPage); }

        // 类别筛选与编辑表单都从服务端全量分页取得；刷新后用主键找回原选项。
        api_.loadAll(this, endpoint(Resource::category), [this, targetPage](BusinessResult result) {
            const auto selectedId = categoryFilter_->currentData().toInt();
            categoryFilter_->clear();
            categoryFilter_->addItem("全部类别", 0);
            if (result.ok()) {
                for (const auto& item : result.data.value("items").toArray()) {
                    const auto category = item.toObject();
                    const auto id = category.value("readerCategoryId").toInt();
                    const auto name = category.value("categoryName").toString();
                    if (id <= 0 || name.isEmpty()) {
                        result = {0, {}, "PROTOCOL", "类别数据异常，请刷新。"};
                        categoryFilter_->clear();
                        break;
                    }
                    categoryFilter_->addItem(name, id);
                    categoryFilter_->setItemData(categoryFilter_->count() - 1, name.toHtmlEscaped(), Qt::ToolTipRole);
                }
            }
            const bool hasCategories = result.ok() && categoryFilter_->count() > 1;
            add_->setEnabled(hasCategories);
            categoryFilter_->setEnabled(hasCategories);
            if (!result.ok()) {
                feedback_.clear();
                display(result, {});
                return;
            }
            categoryFilter_->setCurrentIndex(qMax(0, categoryFilter_->findData(selectedId)));
            list(targetPage);
        });
    }

    void list(int targetPage) {
        auto params = query(targetPage);
        const auto term = search_->text().trimmed();
        if (!term.isEmpty()) { params.insert("keyword", term); }
        if (categoryFilter_) {
            const int id = categoryFilter_->currentData().toInt();
            if (id > 0) { params.insert("readerCategoryId", QString::number(id)); }
            const auto active = activeFilter_->currentData().toString();
            if (!active.isEmpty()) { params.insert("isActive", active); }
        }
        api_.get(this, endpoint(resource_), params, [this](BusinessResult result) {
            const auto empty = resource_ == Resource::category ? "没有找到读者类别。请调整查询条件或新增类别。" :
                categoryFilter_->count() <= 1 ? "暂无可选类别，请先在读者类别管理中新增类别。" :
                "没有找到读者。请调整筛选条件或新增读者。";
            if (!display(result, [this](int row, const QJsonObject& entry) { renderRow(row, entry); }, empty)) {
                if (!busy()) { feedback_.clear(); }
                return;
            }
            if (!feedback_.isEmpty()) {
                if (table()->rowCount() == 0) { feedback_ += " 当前列表为空。"; }
                notice(feedback_);
                feedback_.clear();
            }
        });
    }

    void renderRow(int row, const QJsonObject& item) {
        if (resource_ == Resource::category) {
            cell(row, 0, item.value("categoryName").toString());
            cell(row, 1, QString("%1 册").arg(item.value("maxBorrowCount").toInt()));
            cell(row, 2, QString("%1 天").arg(item.value("borrowPeriodDays").toInt()));
            return;
        }
        const auto number = item.value("readerNumber").toString();
        const auto login = item.value("loginName").toString();
        const bool active = item.value("isActive").toBool();
        cell(row, 0, number == login ? number : number + " / " + login);
        cell(row, 1, item.value("displayName").toString());
        cell(row, 2, item.value("currentReaderCategoryName").toString());
        cell(row, 3, active ? "允许新借" : "暂停新借", active ? "#13725d" : "#a95a1c");
    }

    void openEditor(Operation operation) {
        // 关闭后 WA_DeleteOnClose 延迟释放。确认框已隐藏时允许立即重新操作。
        if (busy() || (editor_ && editor_->isVisible())) { return; }
        const auto id = operation == Operation::create ? 0 : selected().value(idField(resource_)).toInt();
        if (operation != Operation::create && id <= 0) { return; }
        auto* dialog = new ReaderEditor(api_, resource_, operation, id, this);
        editor_ = dialog;
        connect(dialog, &QDialog::accepted, this, [this, dialog, operation] {
            if (operation == Operation::remove) {
                feedback_ = resource_ == Resource::category ? "已删除读者类别。" : "已删除读者及其登录账户。";
                refresh(page());
                return;
            }
            const bool category = resource_ == Resource::category;
            if (operation == Operation::create) {
                feedback_ = category ? "已新增读者类别。" : "已新增读者并开通登录账户。";
                resetFilters();
                search_->setText(dialog->saved().value(category ? "categoryName" : "readerNumber").toString());
                refresh();
            } else {
                feedback_ = category ? "已更新类别和借阅规则。" : "已更新读者资料。";
                refresh(page());
            }
        });
        connect(dialog, &QDialog::rejected, this, [this, dialog] {
            if (dialog->needsRefresh()) { refresh(page()); }
        });
        dialog->begin();
    }

    BusinessApi& api_;
    Resource resource_;
    QLineEdit* search_;
    QComboBox* categoryFilter_ = nullptr;
    QComboBox* activeFilter_ = nullptr;
    QPushButton* add_;
    QPointer<ReaderEditor> editor_;
    QString feedback_;
};
}  // namespace

QWidget* createPage(BusinessApi& api, int navId, QWidget* parent) {
    if (navId == 3) { return new ReaderPage(api, Resource::category, parent); }
    if (navId == 4) { return new ReaderPage(api, Resource::reader, parent); }
    return nullptr;
}
}  // namespace desktop::readers
