#pragma once

class QWidget;
namespace desktop { class BusinessApi; }
namespace desktop::loans {
QWidget* createPage(BusinessApi&, int navId, QWidget* parent);
}  // namespace desktop::loans
