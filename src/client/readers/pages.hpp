#pragma once

class QWidget;
namespace desktop {
class BusinessApi;
namespace readers {
QWidget* createPage(BusinessApi&, int navId, QWidget* parent);
}  // namespace readers
}  // namespace desktop
