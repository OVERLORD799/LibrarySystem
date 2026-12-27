#pragma once
#include "business_api.hpp"
#include "books/replies.hpp"
#include <QDialog>

class QLabel;

namespace desktop::books {
using Saved = std::function<void(const QJsonObject&)>;
using Added = std::function<void(int)>;

QSize dialogRoom(const QWidget* parent);
void showCategoryForm(BusinessApi&, QWidget* parent, const QJsonObject& row, Saved);
void showBookForm(BusinessApi&, QWidget* parent, const QJsonObject& row, Saved);
void showLocationForm(BusinessApi&, QWidget* parent, const QJsonObject& row, Saved);
void showDeleteForm(BusinessApi&, QWidget* parent, const Target&, const QString& description, Saved);
void showBatch(BusinessApi&, QWidget* parent, const QJsonObject& book, Added);

class SubmitDialog : public QDialog {
public:
    explicit SubmitDialog(QWidget* parent);
    void reject() override;
protected:
    void closeEvent(QCloseEvent*) override;
    static void showMessage(QLabel*, const QString&, bool error = false);
    bool pending_ = false;
};
}  // namespace desktop::books
