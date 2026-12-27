#include "books/dialogs.hpp"
#include "books/csv.hpp"
#include "ui_batch_dialog.h"
#include <QFile>
#include <QFileDialog>
#include <QHeaderView>
#include <QThread>
#include <memory>

namespace desktop::books {
namespace {
CsvResult readFile(const QString& path) {
    QFile file(path);
    if (!file.open(QIODevice::ReadOnly)) { return {{}, 0, "无法打开 CSV 文件，请检查路径与读取权限。"}; }
    // 超出常规千行 UTF-8 批次的文件不一次性全部载入内存；服务端另行核对 JSON 字节数。
    constexpr qint64 limit = 2 * 1024 * 1024;
    const auto bytes = file.read(limit + 1);
    if (file.error() != QFileDevice::NoError) { return {{}, 0, "读取 CSV 文件失败。"}; }
    if (bytes.size() > limit || !file.atEnd()) {
        return {{}, 0, "文件超过 2 MiB，请检查 CSV 数据与单批 1000 册限制。"};
    }
    return parseCsv(bytes);
}

class BatchDialog final : public SubmitDialog {
public:
    BatchDialog(BusinessApi& api, QWidget* parent, const QJsonObject& book, Added added)
        : SubmitDialog(parent), api_(api), added_(std::move(added)), bookId_(book["bookId"].toInt()) {
        ui_.setupUi(this);
        setObjectName(bookId_ ? "quantityDialog" : "csvDialog");
        setWindowTitle(bookId_ ? "新增馆藏副本" : "导入 CSV 馆藏副本");
        ui_.heading->setText(windowTitle());
        ui_.heading->setProperty("kind", "heading");
        ui_.hint->setProperty("kind", "hint");
        ui_.fileRow->setVisible(!bookId_);
        ui_.manualRow->setVisible(bookId_ > 0);
        if (bookId_) {
            const auto title = book["title"].toString();
            const auto description = QString("书目 %1　《%2》").arg(bookId_).arg(title);
            ui_.hint->setToolTip(description.toHtmlEscaped());
            ui_.hint->setText(ui_.hint->fontMetrics().elidedText(description.simplified(), Qt::ElideRight, 458));
            ui_.batchRows->setColumnHidden(0, true);
        } else {
            ui_.hint->setText("UTF-8 文件，首行为 BookID,Quantity,ShelfLocation。一次最多 1000 册。");
        }
        auto* grid = ui_.batchRows;
        grid->horizontalHeader()->setDefaultAlignment(Qt::AlignLeft | Qt::AlignVCenter);
        grid->horizontalHeader()->setSectionResizeMode(3, QHeaderView::Stretch);
        grid->verticalHeader()->setDefaultSectionSize(40);
        grid->setColumnWidth(0, 88);
        grid->setColumnWidth(1, 110);
        grid->setColumnWidth(2, 84);
        for (auto* button : {ui_.chooseCsv, ui_.cancelBatch, ui_.previewBatch}) {
            button->setProperty("kind", "secondary");
        }
        connect(ui_.chooseCsv, &QPushButton::clicked, this, &BatchDialog::choose);
        connect(ui_.csvPath, &QLineEdit::textChanged, this, [this](const QString& path) {
            ui_.csvPath->setToolTip(path.isEmpty() ? QString{} : QString("<p>%1</p>").arg(path.toHtmlEscaped()));
            invalidate();
        });
        connect(ui_.quantity, &QSpinBox::valueChanged, this, &BatchDialog::invalidate);
        connect(ui_.shelfLocation, &QLineEdit::textChanged, this, &BatchDialog::invalidate);
        connect(ui_.previewBatch, &QPushButton::clicked, this, &BatchDialog::preview);
        connect(ui_.commitBatch, &QPushButton::clicked, this, &BatchDialog::submit);
        connect(ui_.cancelBatch, &QPushButton::clicked, this, &BatchDialog::reject);
        invalidate();
        if (maximumHeight() < 510) {
            ui_.layout->setContentsMargins(18, 12, 18, 12);
            ui_.layout->setSpacing(8);
            grid->setMinimumHeight(90);
        }
        const auto preferred = bookId_ ? QSize(560, 340) : QSize(670, 490);
        resize(preferred.boundedTo(maximumSize()));
    }

private:
    void choose() {
        auto* selector = new QFileDialog(this, "选择馆藏 CSV 文件", {}, "CSV 文件 (*.csv)");
        selector->setAttribute(Qt::WA_DeleteOnClose);
        selector->setFileMode(QFileDialog::ExistingFile);
        connect(selector, &QFileDialog::fileSelected, ui_.csvPath, &QLineEdit::setText);
        selector->open();
    }
    void invalidate() {
        items_ = {};
        count_ = 0;
        ui_.batchRows->setRowCount(0);
        ui_.commitBatch->setEnabled(false);
        showMessage(ui_.batchMessage, "预览只校验数据，确认后整批入库。");
    }
    void busy(bool value) {
        ui_.fileRow->setEnabled(!value);
        ui_.manualRow->setEnabled(!value);
        ui_.previewBatch->setEnabled(!value);
        ui_.commitBatch->setEnabled(false);
        ui_.cancelBatch->setEnabled(!pending_);
    }
    void preview() {
        invalidate();
        if (bookId_) {
            const auto place = ui_.shelfLocation->text();
            if (place.trimmed().isEmpty() || place.size() > 80) {
                return showMessage(ui_.batchMessage, "请填写存放位置，最多 80 个字符。", true);
            }
            items_.append(QJsonObject{{"bookId", bookId_}, {"sourceLine", 1},
                                      {"quantity", ui_.quantity->value()}, {"shelfLocation", place}});
            validate();
            return;
        }
        const auto path = ui_.csvPath->text().trimmed();
        if (!path.endsWith(".csv", Qt::CaseInsensitive)) {
            return showMessage(ui_.batchMessage, "请选择扩展名为 .csv 的 UTF-8 文件。", true);
        }
        busy(true);
        showMessage(ui_.batchMessage, "正在读取 CSV 文件…");
        // 文件可能位于较慢的设备。工作线程只拿路径与独立结果，窗口提前关闭时丢弃回调。
        auto parsed = std::make_shared<CsvResult>();
        auto* worker = QThread::create([path, parsed] { *parsed = readFile(path); });
        connect(worker, &QThread::finished, worker, &QObject::deleteLater);
        connect(worker, &QThread::finished, this, [this, parsed] {
            if (!parsed->ok()) {
                busy(false);
                const auto line = parsed->errorLine ? QString("第 %1 行 · ").arg(parsed->errorLine) : QString{};
                showMessage(ui_.batchMessage, line + parsed->error, true);
                return;
            }
            items_ = std::move(parsed->items);
            validate();
        });
        worker->start();
    }
    void populate() {
        auto* grid = ui_.batchRows;
        grid->setRowCount(static_cast<int>(items_.size()));
        count_ = 0;
        for (int row = 0; row < items_.size(); ++row) {
            const auto entry = items_.at(row).toObject();
            count_ += entry["quantity"].toInt();
            for (int i = 0; i < 3; ++i) {
                const auto key = i == 0 ? "sourceLine" : i == 1 ? "bookId" : "quantity";
                grid->setItem(row, i, new QTableWidgetItem(QString::number(entry[key].toInt())));
            }
            const auto shelf = entry["shelfLocation"].toString();
            auto shown = shelf;
            shown.replace("\r\n", "\n").replace("\n", " ↵ ");
            auto* place = new QTableWidgetItem(shown);
            place->setToolTip(shelf.toHtmlEscaped());
            grid->setItem(row, 3, place);
        }
    }
    void error(const BusinessResult& result) {
        const auto issues = result.data["error"].toObject()["issues"].toArray();
        auto* table = ui_.batchRows;
        if (issues.isEmpty()) { return showMessage(ui_.batchMessage, result.message, true); }
        const auto first = issues.at(0).toObject();
        const int row = first["recordNumber"].toInt() - 1;
        if (row >= 0 && row < table->rowCount()) {
            table->selectRow(row);
            table->scrollToItem(table->item(row, 1));
        }
        const auto line = first["sourceLine"].toInt();
        const auto prefix = !bookId_ && line ? QString("第 %1 行 · ").arg(line) : QString{};
        const auto more = issues.size() > 1 ? QString(" 另有 %1 处错误。").arg(issues.size() - 1) : QString{};
        showMessage(ui_.batchMessage, prefix + first["reason"].toString() + more, true);
    }
    void validate() {
        populate();
        busy(true);
        showMessage(ui_.batchMessage, "正在核对书目和数量…");
        api_.post(this, "/api/copies/batch", {{"previewOnly", true}, {"items", items_}},
            [this](const BusinessResult& result) {
                busy(false);
                if (!result.ok()) { return error(result); }
                if (result.status != 200 || result.data["recordCount"].toInt() != items_.size() ||
                    result.data["totalCopies"].toInt() != count_) {
                    return showMessage(ui_.batchMessage, "预览结果与录入内容不符，请重新校验。", true);
                }
                ui_.commitBatch->setEnabled(true);
                showMessage(ui_.batchMessage, QString("校验通过 · %1 条记录，共 %2 册。尚未写入馆藏。")
                            .arg(items_.size()).arg(count_));
            });
    }
    void submit() {
        if (pending_ || !ui_.commitBatch->isEnabled() || items_.isEmpty()) { return; }
        pending_ = true;
        busy(true);
        showMessage(ui_.batchMessage, "正在整批入库…");
        // 只提交已经预览的内容，不重新读取可能被修改过的本地文件。服务端会再次完整校验。
        api_.post(this, "/api/copies/batch", {{"previewOnly", false}, {"items", items_}},
            [this](const BusinessResult& result) {
                pending_ = false;
                if (!result.ok()) {
                    const bool uncertain = !result.status || result.code == "COMMIT_UNKNOWN" || result.code == "PROTOCOL";
                    busy(uncertain);
                    if (uncertain) { ui_.cancelBatch->setText("关闭"); }
                    return error(result);
                }
                if (!validCopyBatch(result.status, result.data, items_)) {
                    busy(true);
                    ui_.cancelBatch->setText("关闭");
                    return showMessage(ui_.batchMessage, "入库结果异常，请关闭后核对馆藏。", true);
                }
                added_(count_);
                accept();
            });
    }
    Ui::BatchDialog ui_;
    BusinessApi& api_;
    Added added_;
    int bookId_;
    QJsonArray items_;
    int count_ = 0;
};
}  // namespace

void showBatch(BusinessApi& api, QWidget* parent, const QJsonObject& book, Added added) {
    auto* dialog = new BatchDialog(api, parent, book, std::move(added));
    dialog->open();
}
}  // namespace desktop::books
