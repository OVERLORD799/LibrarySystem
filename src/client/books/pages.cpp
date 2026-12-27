#include "books/pages.hpp"
#include "books/dialogs.hpp"
#include "list_page.hpp"
#include <QCheckBox>
#include <QVBoxLayout>

namespace desktop::books {
namespace {
const QString categoriesPath = "/api/book-categories";
const QString booksPath = "/api/books";

class BookList : public ListPage {
public:
    BookList(BusinessApi& api, QWidget* parent, Resource resource)
        : ListPage(parent), api_(api), resource_(resource) {}
protected:
    void addSearchButton() {
        auto* button = new QPushButton("查询", this);
        button->setObjectName("searchButton");
        button->setProperty("kind", "secondary");
        filters()->addWidget(button);
        connect(button, &QPushButton::clicked, this, [this] { refresh(); });
    }
    void reload(const QString& info, int page) {
        feedback_ = info;
        refresh(page);
    }
    void showRows(const BusinessResult& result, const Render& render, const QString& emptyText) {
        if (display(result, render, emptyText) && !feedback_.isEmpty()) {
            notice(feedback_ + (table()->rowCount() ? QString{} : " " + emptyText));
        }
        if (!busy()) { feedback_.clear(); }
    }
    // 打开编辑器时重新查询完整单条数据，避免用旧列表中的类别和位置覆盖近期修改。
    void editRecord(const Saved& openForm) {
        const auto row = selected();
        if (busy() || row.isEmpty()) { return; }
        if (!validRecord(resource_, row)) { return notice("选中记录格式异常，请刷新列表。", true); }
        const auto target = Target::fromSelection(resource_, row);
        setBusy(true);
        api_.get(this, target.path(), {}, [this, target, openForm](const BusinessResult& result) {
            setBusy(false);
            if (!result.ok()) { return notice(result.message, true); }
            if (!target.acceptsDetail(result.status, result.data)) {
                return notice("详情与所选记录不符或字段不完整，请刷新后核对。", true);
            }
            openForm(result.data);
        });
    }
    void removeRecord(const QString& description) {
        const auto row = selected();
        if (busy() || row.isEmpty()) { return; }
        if (!validRecord(resource_, row)) { return notice("选中记录格式异常，请刷新列表。", true); }
        showDeleteForm(api_, this, Target::fromSelection(resource_, row), description, [this](const QJsonObject&) {
            reload("已删除。", page());
        });
    }
    BusinessApi& api_;
private:
    const Resource resource_;
    QString feedback_;
};

class CategoryPage final : public BookList {
public:
    CategoryPage(BusinessApi& api, QWidget* parent) : BookList(api, parent, Resource::category) {
        setObjectName("bookCategoriesPage");
        keyword_ = search("搜索类别名称");
        addSearchButton();
        columns({"类别编号", "图书类别名称"}, {130, 0});
        connect(action("新增类别", "addBookCategory", "primary"), &QPushButton::clicked, this,
                [this] { edit({}); });
        connect(action("编辑", "editBookCategory", "secondary", true), &QPushButton::clicked, this,
                &CategoryPage::editSelected);
        connect(table(), &QTableWidget::cellDoubleClicked, this, &CategoryPage::editSelected);
        connect(action("删除", "deleteBookCategory", "danger", true), &QPushButton::clicked, this, [this] {
            removeRecord("确定删除类别“" + selected()["categoryName"].toString() +
                         "”吗？已有书目使用的类别无法删除。");
        });
        connect(this, &ListPage::reloadRequested, this, &CategoryPage::load);
        refresh();
    }
private:
    void editSelected() {
        editRecord([this](const QJsonObject& row) { edit(row); });
    }
    void edit(const QJsonObject& row) {
        showCategoryForm(api_, this, row, [this](const QJsonObject& saved) {
            keyword_->setText(saved["categoryName"].toString());
            reload("类别已保存。清除搜索条件可查看全部类别。", 1);
        });
    }
    void load(int target) {
        Query fields = query(target);
        if (const auto term = keyword_->text().trimmed(); !term.isEmpty()) { fields["keyword"] = term; }
        api_.get(this, categoriesPath, fields, [this](const BusinessResult& result) {
            showRows(result, [this](int row, const QJsonObject& entry) {
                cell(row, 0, QString::number(entry["bookCategoryId"].toInt()));
                cell(row, 1, entry["categoryName"].toString());
            }, "暂无匹配类别，可更换关键词或新增类别。");
        });
    }
    QLineEdit* keyword_;
};

class CopiesPage final : public BookList {
public:
    CopiesPage(BusinessApi& api, QWidget* parent, const QJsonObject& book)
        : BookList(api, parent, Resource::copy), book_(book) {
        setObjectName("copiesPage");
        auto* title = new QLabel(this);
        title->setTextFormat(Qt::PlainText);
        title->setProperty("kind", "heading");
        const auto label = QString("书目 %1　《%2》").arg(book["bookId"].toInt()).arg(book["title"].toString());
        title->setToolTip(label.toHtmlEscaped());
        title->setText(title->fontMetrics().elidedText(label.simplified(), Qt::ElideRight, 338));
        filters()->addWidget(title, 1);
        state_ = new QComboBox(this);
        state_->setObjectName("copyStatusFilter");
        state_->addItem("全部状态", "");
        state_->addItem("可借", "false");
        state_->addItem("已借出", "true");
        filters()->addWidget(state_);
        connect(state_, &QComboBox::activated, this, [this] { refresh(); });
        columns({"副本号", "存放位置", "当前状态"}, {115, 0, 120});
        connect(action("新增副本", "addCopies", "primary"), &QPushButton::clicked, this, [this] {
            showBatch(api_, this, book_, [this](int count) {
                state_->setCurrentIndex(0);
                reload(QString("已新增 %1 册副本。").arg(count), 1);
            });
        });
        connect(action("修改位置", "editCopy", "secondary", true), &QPushButton::clicked, this,
                &CopiesPage::editSelected);
        connect(table(), &QTableWidget::cellDoubleClicked, this, &CopiesPage::editSelected);
        connect(action("删除", "deleteCopy", "danger", true), &QPushButton::clicked, this, [this] {
            removeRecord(QString("确定删除副本 %1 吗？已有借阅历史的副本无法删除。")
                         .arg(selected()["copyId"].toInt()));
        });
        connect(this, &ListPage::reloadRequested, this, &CopiesPage::load);
        refresh();
    }
private:
    void editSelected() {
        editRecord([this](const QJsonObject& row) {
            showLocationForm(api_, this, row, [this](const QJsonObject&) { reload("存放位置已更新。", page()); });
        });
    }
    void load(int target) {
        Query fields = query(target);
        if (state_->currentIndex() > 0) { fields["isBorrowed"] = state_->currentData().toString(); }
        const auto path = QString("/api/books/%1/copies").arg(book_["bookId"].toInt());
        api_.get(this, path, fields, [this](const BusinessResult& result) {
            showRows(result, [this](int row, const QJsonObject& entry) {
                cell(row, 0, QString::number(entry["copyId"].toInt()));
                auto location = entry["shelfLocation"].toString();
                cell(row, 1, location.replace("\r\n", "\n").replace("\n", " ↵ "));
                const bool occupied = entry["isBorrowed"].toBool();
                cell(row, 2, occupied ? "已借出" : "可借", occupied ? "#90601b" : "#11705d");
            }, "未找到符合条件的副本。");
        });
    }
    QJsonObject book_;
    QComboBox* state_;
};

class CatalogPage final : public BookList {
public:
    CatalogPage(BusinessApi& api, QWidget* parent) : BookList(api, parent, Resource::book) {
        setObjectName("booksPage");
        keyword_ = search("搜索书名、作者或 ISBN");
        category_ = new QComboBox(this);
        category_->setObjectName("bookCategoryFilter");
        category_->setMinimumWidth(148);
        category_->setMaximumWidth(236);
        category_->setSizeAdjustPolicy(QComboBox::AdjustToMinimumContentsLengthWithIcon);
        category_->addItem("全部图书类别", 0);
        filters()->addWidget(category_, 1);
        connect(category_, &QComboBox::currentTextChanged, this, [this](const QString& name) {
            category_->setToolTip(name.toHtmlEscaped());
        });
        available_ = new QCheckBox("只看可借", this);
        available_->setObjectName("availableOnly");
        filters()->addWidget(available_);
        addSearchButton();
        connect(category_, &QComboBox::activated, this, [this] { refresh(); });
        connect(available_, &QCheckBox::clicked, this, [this] { refresh(); });

        // 书目号同时是 CSV 导入所需 BookID，类别只显示名称。
        columns({"书目号", "书名", "类别", "作者", "出版社", "ISBN", "可借", "总量"},
                {82, 0, 156, 105, 124, 146, 68, 68});
        connect(action("新增图书", "addBook", "primary"), &QPushButton::clicked, this, [this] { edit({}); });
        connect(action("编辑", "editBook", "secondary", true), &QPushButton::clicked, this,
                &CatalogPage::editSelected);
        connect(table(), &QTableWidget::cellDoubleClicked, this, &CatalogPage::editSelected);
        connect(action("删除", "deleteBook", "danger", true), &QPushButton::clicked, this, [this] {
            removeRecord("确定删除《" + selected()["title"].toString() +
                         "》吗？已有馆藏副本的书目无法删除。");
        });
        connect(action("馆藏副本", "manageCopies", "secondary", true), &QPushButton::clicked, this,
                &CatalogPage::manageCopies);
        connect(action("导入 CSV", "importCsv"), &QPushButton::clicked, this, [this] {
            showBatch(api_, this, {}, [this](int count) { reload(QString("已导入 %1 册馆藏副本。").arg(count), page()); });
        });
        connect(this, &ListPage::reloadRequested, this, &CatalogPage::load);
        refresh();
    }
private:
    void editSelected() {
        editRecord([this](const QJsonObject& row) { edit(row); });
    }
    void edit(const QJsonObject& row) {
        showBookForm(api_, this, row, [this](const QJsonObject& saved) {
            keyword_->setText(saved["title"].toString());
            category_->setCurrentIndex(0);
            available_->setChecked(false);
            reload(QString("书目 %1 已保存。清除搜索条件可查看全部书目。").arg(saved["bookId"].toInt()), 1);
        });
    }
    void manageCopies() {
        if (busy() || selected().isEmpty()) { return; }
        if (!validRecord(Resource::book, selected())) {
            return notice("书目信息异常，请刷新列表再管理副本。", true);
        }
        auto* dialog = new QDialog(this);
        dialog->setAttribute(Qt::WA_DeleteOnClose);
        dialog->setWindowTitle("馆藏副本管理");
        dialog->setObjectName("copiesDialog");
        auto* layout = new QVBoxLayout(dialog);
        layout->setContentsMargins(0, 0, 0, 0);
        auto* copies = new CopiesPage(api_, dialog, selected());
        layout->addWidget(copies);
        const auto room = dialogRoom(this);
        if (room.height() < 510) {
            copies->layout()->setContentsMargins(14, 12, 14, 12);
            copies->layout()->setSpacing(7);
        }
        dialog->setMaximumSize(room);
        dialog->resize(QSize(760, 550).boundedTo(room));
        connect(dialog, &QDialog::finished, this, [this] { refresh(page()); });
        dialog->open();
    }
    void load(int target) {
        // 刷新时也遍历全量类别，新增、改名或删除后不沿用已过期的筛选值。
        api_.loadAll(this, categoriesPath, [this, target](const BusinessResult& categories) {
            if (!categories.ok()) {
                category_->setEnabled(false);
                showRows(categories, {}, {});
                return;
            }
            const int previous = category_->currentData().toInt();
            category_->clear();
            category_->addItem("全部图书类别", 0);
            const auto items = categories.data["items"].toArray();
            for (const auto& item : items) {
                const auto entry = item.toObject();
                const auto name = entry["categoryName"].toString();
                category_->addItem(name, entry["bookCategoryId"].toInt());
                category_->setItemData(category_->count() - 1, name.toHtmlEscaped(), Qt::ToolTipRole);
            }
            category_->setCurrentIndex(qMax(0, category_->findData(previous)));
            category_->setEnabled(true);
            queryBooks(target);
        });
    }
    void queryBooks(int target) {
        Query fields = query(target);
        if (const auto term = keyword_->text().trimmed(); !term.isEmpty()) { fields["keyword"] = term; }
        if (category_->currentIndex() > 0) { fields["bookCategoryId"] = category_->currentData().toString(); }
        if (available_->isChecked()) { fields["availableOnly"] = "true"; }
        api_.get(this, booksPath, fields, [this](const BusinessResult& result) {
            showRows(result, [this](int row, const QJsonObject& entry) {
                cell(row, 0, QString::number(entry["bookId"].toInt()));
                cell(row, 1, entry["title"].toString());
                cell(row, 2, entry["categoryName"].toString());
                cell(row, 3, entry["author"].toString());
                cell(row, 4, entry["publisher"].toString("—"));
                cell(row, 5, entry["isbn"].toString("—"));
                const int available = entry["availableCopies"].toInt();
                cell(row, 6, QString::number(available), available > 0 ? "#11705d" : "#a14b2f");
                cell(row, 7, QString::number(entry["totalCopies"].toInt()));
            }, "暂无匹配书目，可调整搜索条件或新增图书。");
        });
    }
    QLineEdit* keyword_;
    QComboBox* category_;
    QCheckBox* available_;
};
}  // namespace

QWidget* createPage(BusinessApi& api, int navId, QWidget* parent) {
    if (navId == 1) { return new CategoryPage(api, parent); }
    if (navId == 2) { return new CatalogPage(api, parent); }
    return nullptr;
}
}  // namespace desktop::books
