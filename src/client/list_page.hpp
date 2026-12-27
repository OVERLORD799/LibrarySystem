#pragma once
#include "business_api.hpp"
#include <QComboBox>
#include <QHBoxLayout>
#include <QLabel>
#include <QLineEdit>
#include <QPushButton>
#include <QTableWidget>
#include <QWidget>
#include <memory>

namespace Ui { class ListPage; }
namespace desktop {
// 业务页共享搜索、操作条、表格及分页。行保留原对象，界面只展示便于阅读的字段。
class ListPage : public QWidget {
    Q_OBJECT
public:
    explicit ListPage(QWidget* parent = nullptr);
    ~ListPage() override;
    QHBoxLayout* filters() const;
    QHBoxLayout* actions() const;
    QTableWidget* table() const;
    QLineEdit* search(const QString& placeholder);
    QPushButton* action(const QString& text, const QString& name, const QString& kind = "secondary",
                        bool needsSelection = false);
    void columns(const QStringList& titles, const QList<int>& widths); // 0 = stretch
    void cell(int row, int column, const QString& value, const QString& color = {});
    void notice(const QString& message, bool error = false);
    void setBusy(bool value);
    bool busy() const { return busy_; }
    int page() const { return page_; }
    int pageSize() const;
    Query query(int targetPage) const;
    QJsonObject selected() const;
    void refresh(int targetPage = 1);
    using Render = std::function<void(int row, const QJsonObject&)>;
    bool display(const BusinessResult&, const Render&, const QString& empty = "暂无记录");
signals:
    void reloadRequested(int page);
private:
    bool eventFilter(QObject*, QEvent*) override;
    void sizeColumns();
    void updateButtons();
    QList<int> flexible_;
    bool sizing_ = false;
    std::unique_ptr<Ui::ListPage> ui_;
    int page_ = 1, total_ = 0;
    QJsonArray rows_;
    QList<QPushButton*> selectionActions_;
    bool busy_ = false;
};
}  // namespace desktop
