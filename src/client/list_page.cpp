#include "list_page.hpp"
#include "artwork.hpp"
#include "ui_list_page.h"
#include <QEvent>
#include <QHeaderView>
#include <QScopedValueRollback>
#include <QStyle>

namespace desktop {
ListPage::ListPage(QWidget* parent) : QWidget(parent), ui_(std::make_unique<Ui::ListPage>()) {
    ui_->setupUi(this);
    setProperty("business", true);
    ui_->listNotice->hide();
    ui_->records->verticalHeader()->setDefaultSectionSize(42);
    ui_->records->horizontalHeader()->setDefaultAlignment(Qt::AlignLeft | Qt::AlignVCenter);
    ui_->records->horizontalHeader()->setMinimumSectionSize(65);
    ui_->records->setHorizontalScrollMode(QAbstractItemView::ScrollPerPixel);
    ui_->records->setMinimumHeight(135);
    for (const int size : {10, 20, 50, 100}) { ui_->pageSize->addItem(QString("%1 条/页").arg(size), size); }
    ui_->pageSize->setCurrentIndex(1);
    ui_->refreshList->setIcon(glyph(Icon::refresh, "#186753", 16));
    for (auto* button : {ui_->refreshList, ui_->previousPage, ui_->nextPage}) {
        button->setProperty("kind", "secondary");
        button->setCursor(Qt::PointingHandCursor);
    }
    connect(ui_->records, &QTableWidget::itemSelectionChanged, this, &ListPage::updateButtons);
    connect(ui_->refreshList, &QPushButton::clicked, this, [this] { refresh(page_); });
    connect(ui_->previousPage, &QPushButton::clicked, this, [this] { refresh(page_ - 1); });
    connect(ui_->nextPage, &QPushButton::clicked, this, [this] { refresh(page_ + 1); });
    connect(ui_->pageSize, &QComboBox::currentIndexChanged, this, [this] { refresh(); });
    updateButtons();
}
ListPage::~ListPage() = default;
QHBoxLayout* ListPage::filters() const { return ui_->filters; }
QHBoxLayout* ListPage::actions() const { return ui_->actions; }
QTableWidget* ListPage::table() const { return ui_->records; }
int ListPage::pageSize() const { return ui_->pageSize->currentData().toInt(); }
Query ListPage::query(int target) const {
    return {{"page", QString::number(target)}, {"pageSize", QString::number(pageSize())}};
}
QLineEdit* ListPage::search(const QString& placeholder) {
    auto* input = new QLineEdit(this);
    input->setObjectName("searchText");
    input->setPlaceholderText(placeholder);
    input->setClearButtonEnabled(true);
    input->setMaxLength(200);
    input->setMinimumWidth(158);
    filters()->addWidget(input, 1);
    connect(input, &QLineEdit::returnPressed, this, [this] { refresh(); });
    return input;
}
QPushButton* ListPage::action(const QString& text, const QString& name, const QString& kind, bool needsSelection) {
    auto* button = new QPushButton(text, this);
    button->setObjectName(name);
    button->setProperty("kind", kind);
    button->setCursor(Qt::PointingHandCursor);
    actions()->addWidget(button);
    if (needsSelection) {
        selectionActions_.append(button);
        button->setEnabled(!selected().isEmpty());
    }
    return button;
}
void ListPage::columns(const QStringList& labels, const QList<int>& widths) {
    auto* grid = table();
    flexible_.clear();
    grid->setColumnCount(static_cast<int>(labels.size()));
    grid->setHorizontalHeaderLabels(labels);
    for (int i = 0; i < grid->columnCount(); ++i) {
        const auto width = widths.value(i);
        grid->horizontalHeader()->setSectionResizeMode(i, QHeaderView::Interactive);
        if (width) { grid->setColumnWidth(i, width); }
        else { flexible_.append(i); }
    }
    grid->viewport()->installEventFilter(this);
    connect(grid->horizontalHeader(), &QHeaderView::sectionResized, this, [this](int column) {
        if (!flexible_.contains(column)) { sizeColumns(); }
    });
    sizeColumns();
}
bool ListPage::eventFilter(QObject* node, QEvent* event) {
    if (event->type() == QEvent::Resize && node == table()->viewport()) { sizeColumns(); }
    return QWidget::eventFilter(node, event);
}
void ListPage::sizeColumns() {
    if (sizing_ || flexible_.isEmpty()) { return; }
    const QScopedValueRollback<bool> guard(sizing_, true);
    auto* grid = table();
    int space = grid->viewport()->width();
    for (int i = 0; i < grid->columnCount(); ++i) {
        if (!flexible_.contains(i)) { space -= grid->columnWidth(i); }
    }
    // 小窗口允许横向滚动，不要把最需要阅读的书名、类别、姓名挤成两个字。
    int remaining = static_cast<int>(flexible_.size());
    for (int i : flexible_) {
        const int width = qMax(164, space / remaining);
        grid->setColumnWidth(i, width);
        space -= width;
        --remaining;
    }
}
void ListPage::cell(int row, int column, const QString& value, const QString& color) {
    auto* item = new QTableWidgetItem(value);
    item->setToolTip(value.toHtmlEscaped());
    if (!color.isEmpty()) { item->setForeground(QColor(color)); }
    table()->setItem(row, column, item);
}
void ListPage::notice(const QString& message, bool error) {
    ui_->listNotice->setText(message);
    ui_->listNotice->setProperty("error", error);
    ui_->listNotice->style()->unpolish(ui_->listNotice);
    ui_->listNotice->style()->polish(ui_->listNotice);
    ui_->listNotice->setVisible(!message.isEmpty());
}
void ListPage::setBusy(bool value) {
    busy_ = value;
    ui_->filterRow->setEnabled(!value);
    ui_->actionBox->setEnabled(!value);
    ui_->refreshList->setEnabled(!value);
    ui_->pageSize->setEnabled(!value);
    table()->setEnabled(!value);
    ui_->refreshList->setText(value ? "处理中…" : "刷新");
    updateButtons();
}
void ListPage::updateButtons() {
    const auto hasSelection = !selected().isEmpty();
    for (auto* button : selectionActions_) { button->setEnabled(!busy_ && hasSelection); }
    ui_->previousPage->setEnabled(!busy_ && page_ > 1);
    ui_->nextPage->setEnabled(!busy_ && static_cast<qint64>(page_) * pageSize() < total_);
}
QJsonObject ListPage::selected() const {
    const int row = table()->currentRow();
    if (row < 0 || row >= rows_.size() || !table()->selectionModel()->isRowSelected(row)) { return {}; }
    return rows_.at(row).toObject();
}
void ListPage::refresh(int targetPage) {
    if (busy_) { return; }
    notice({});
    setBusy(true);
    emit reloadRequested(qMax(1, targetPage));
}
bool ListPage::display(const BusinessResult& result, const Render& render, const QString& empty) {
    const auto& payload = result.data;
    auto* grid = table();
    grid->clearSelection();
    grid->setRowCount(0);
    rows_ = {};
    const int total = payload.value("total").toInt(-1);
    const int page = payload.value("page").toInt();
    const bool valid = result.ok() && total >= 0 && page >= 1 && payload.value("pageSize").toInt() == pageSize()
        && payload.value("items").isArray() && payload.value("items").toArray().size() <= pageSize();
    setBusy(false);
    if (!valid) {
        total_ = 0;
        ui_->rowCount->setText("未获取记录");
        ui_->pageNumber->setText("—");
        updateButtons();
        notice(result.ok() ? "列表格式异常，请刷新。" : result.message, true);
        return false;
    }
    total_ = total;
    page_ = page;
    const auto pages = total_ == 0 ? 1 : (total_ - 1) / pageSize() + 1;
    if (page_ > pages) { refresh(pages); return false; }
    rows_ = payload.value("items").toArray();
    grid->setRowCount(static_cast<int>(rows_.size()));
    for (int i = 0; i < rows_.size(); ++i) { render(i, rows_.at(i).toObject()); }
    ui_->rowCount->setText(QString("共 %1 条").arg(total_));
    ui_->pageNumber->setText(QString("%1 / %2").arg(page_).arg(pages));
    notice(rows_.isEmpty() ? empty : QString{});
    updateButtons();
    return true;
}
}  // namespace desktop
