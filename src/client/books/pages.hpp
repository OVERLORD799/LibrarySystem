#pragma once
class QWidget;
namespace desktop {
class BusinessApi;
namespace books {
QWidget* createPage(BusinessApi&, int navId, QWidget* parent);
}
}  // namespace desktop
