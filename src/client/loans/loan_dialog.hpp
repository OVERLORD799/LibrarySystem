#pragma once
#include "loans/loan_api.hpp"
#include <QDialog>
#include <memory>

namespace Ui { class LoanDialog; }
namespace desktop::loans {
QString localDate(const QJsonValue&, const QString& format = "yyyy-MM-dd HH:mm", int seconds = 0);
QString statusText(const QJsonObject&);

class LoanDialog final : public QDialog {
public:
    LoanDialog(Action, const QJsonObject&, QWidget* parent);
    ~LoanDialog() override;
    void onConfirm(std::function<void()> start);
    void showFailure(const QString& message);
    void reject() override;
private:
    void field(const QString& label, const QString& value);
    std::unique_ptr<Ui::LoanDialog> ui_;
    bool submitting_ = false;
};
}  // namespace desktop::loans
