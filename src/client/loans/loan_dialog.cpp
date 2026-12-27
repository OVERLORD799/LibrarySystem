#include "loans/loan_dialog.hpp"
#include "artwork.hpp"
#include "ui_loan_dialog.h"
#include <QDateTime>
#include <QScreen>

namespace desktop::loans {
QString localDate(const QJsonValue& value, const QString& format, int seconds) {
    const auto utc = QDateTime::fromString(value.toString(), Qt::ISODateWithMs);
    return utc.isValid() ? utc.addSecs(seconds).toLocalTime().toString(format) : "—";
}

QString statusText(const QJsonObject& row) {
    const auto status = row.value("status").toString();
    if (status == "RETURNED") { return "已归还"; }
    if (status == "CANCELLED") { return "已撤销"; }
    return row.value("isOverdue").toBool() ? "已逾期" : "借阅中";
}

void LoanDialog::field(const QString& label, const QString& value) {
    auto* caption = new QLabel(label, ui_->loanBody);
    caption->setProperty("kind", "hint");
    caption->setMinimumWidth(95);
    auto* content = new QLabel(ui_->loanBody);
    content->setTextFormat(Qt::PlainText);
    content->setTextInteractionFlags(Qt::TextSelectableByMouse);
    content->setWordWrap(true);
    content->setText(value.isEmpty() ? "—" : value);
    ui_->loanFacts->addRow(caption, content);
}

LoanDialog::LoanDialog(Action action, const QJsonObject& data, QWidget* parent)
    : QDialog(parent), ui_(std::make_unique<Ui::LoanDialog>()) {
    ui_->setupUi(this);
    setAttribute(Qt::WA_DeleteOnClose);
    setWindowFlag(Qt::WindowContextHelpButtonHint, false);
    const bool book = action == Action::inspectBook || action == Action::borrow;
    const bool detail = action == Action::inspectBook || action == Action::inspectLoan;
    const bool cancel = action == Action::cancel;
    const auto heading = detail ? (book ? "书目详情" : "借阅明细") :
                         book ? "确认借阅" : cancel ? "确认撤销误借" : "确认归还";
    setWindowTitle(heading);
    ui_->loanHeading->setText(heading);
    ui_->loanIcon->setPixmap(glyph(Icon::book, "#176b56", 24).pixmap(24));
    const auto title = data.value("title").toString();
    const auto caption = ui_->loanTitle->fontMetrics().elidedText(title, Qt::ElideRight, 325);
    ui_->loanTitle->setText(caption);
    ui_->loanTitle->setToolTip(title.toHtmlEscaped());
    if (caption != title) { field("完整书名", title); }
    field("图书类别", data.value(book ? "categoryName" : "bookCategoryName").toString());
    if (book) {
        field("作者", data.value("author").toString());
        field("出版社", data.value("publisher").toString());
        field("ISBN", data.value("isbn").toString());
        field("馆藏情况", QString("可借 %1 册，共 %2 册").arg(data.value("availableCopies").toInt())
                                                    .arg(data.value("totalCopies").toInt()));
        ui_->loanHelp->setText(detail ? "可借数量以办理借阅时的实时库存为准。" :
            "系统将自动分配一册可借副本。借出后 10 分钟内可撤销误借。");
    } else {
        const QString precise = "yyyy-MM-dd HH:mm:ss.zzz";
        field("副本号", QString::number(data.value("copyId").toInt()));
        field("借阅状态", statusText(data));
        if (detail) {
            field("读者", data.value("displayName").toString() + "  ·  " + data.value("readerNumber").toString());
            field("当前读者类别", data.value("currentReaderCategoryName").toString());
            field("借出时类别", data.value("readerCategorySnapshot").toString());
        }
        field("借出时间", localDate(data.value("borrowedAt"), precise));
        field("借阅期限", QString("%1 天").arg(data.value("borrowPeriodDaysSnapshot").toInt()));
        field("应还时间", localDate(data.value("dueAt"), precise));
        if (!data.value("returnedAt").isNull()) {
            field("归还时间", localDate(data.value("returnedAt"), precise));
        } else if (!data.value("cancelledAt").isNull()) {
            field("撤销时间", localDate(data.value("cancelledAt"), precise));
        } else if (action != Action::returnBook) {
            field("撤销截止", localDate(data.value("borrowedAt"), precise, 600));
        }
        ui_->loanHelp->setText(detail ? "时间按本机时区显示。借阅期限与应还时间以借出时的规则为准。" :
            cancel ? "仅可在借出后 10 分钟内撤销。撤销后将释放该副本，历史记录仍可查看。" :
                     "归还后将释放该副本，借阅状态更新为已归还。");
    }

    ui_->loanDismiss->setProperty("kind", "secondary");
    ui_->loanDismiss->setText(detail ? "关闭" : "返回");
    ui_->loanDismiss->setCursor(Qt::PointingHandCursor);
    connect(ui_->loanDismiss, &QPushButton::clicked, this, &LoanDialog::reject);
    ui_->loanConfirm->setVisible(!detail);
    ui_->loanConfirm->setProperty("kind", cancel ? "danger" : "primary");
    ui_->loanConfirm->setText(book ? "确认借阅" : cancel ? "确认撤销" : "确认归还");
    ui_->loanConfirm->setCursor(Qt::PointingHandCursor);
    const int room = qMin(screen()->availableGeometry().height() - 80, parent->window()->height());
    resize(518, qMin(room, 244 + ui_->loanFacts->rowCount() * 32));
}

LoanDialog::~LoanDialog() = default;

void LoanDialog::onConfirm(std::function<void()> start) {
    connect(ui_->loanConfirm, &QPushButton::clicked, this, [this, start = std::move(start)] {
        if (submitting_) { return; }
        submitting_ = true;
        ui_->loanConfirm->setEnabled(false);
        ui_->loanDismiss->setEnabled(false);
        ui_->loanConfirm->setText("提交中…");
        start();
    });
}

void LoanDialog::showFailure(const QString& message) {
    submitting_ = false;
    ui_->loanConfirm->hide();
    ui_->loanDismiss->setEnabled(true);
    ui_->loanDismiss->setText("关闭并刷新");
    ui_->loanDismiss->setFocus();
    ui_->loanHelp->setStyleSheet("color: #a43924; background: #fcebe5; border-radius: 7px; padding: 8px;");
    ui_->loanHelp->setText(message);
}

void LoanDialog::reject() {
    if (!submitting_) { QDialog::reject(); }
}
}  // namespace desktop::loans
