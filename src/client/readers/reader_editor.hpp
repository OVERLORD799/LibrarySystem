#pragma once
#include "business_api.hpp"
#include <QDialog>
#include <memory>

namespace Ui { class ReaderEditor; }
namespace desktop::readers {
enum class Operation { create, edit, remove };
enum class Resource { category, reader };

QString endpoint(Resource resource, int id = 0);
QString idField(Resource resource);

class ReaderEditor final : public QDialog {
public:
    ReaderEditor(BusinessApi&, Resource, Operation, int id, QWidget* parent);
    ~ReaderEditor() override;
    void begin();
    const QJsonObject& saved() const { return saved_; }
    bool needsRefresh() const { return needsRefresh_; }
protected:
    void reject() override;
    void closeEvent(QCloseEvent*) override;
private:
    void load();
    void populate(const QJsonObject&);
    void failed(const QString&, bool retry = false);
    void submit();
    bool collect(QJsonObject&);
    void completed(BusinessResult);

    BusinessApi& api_;
    Resource resource_;
    Operation operation_;
    int id_;
    std::unique_ptr<Ui::ReaderEditor> ui_;
    QString saveLabel_;
    bool saving_ = false, needsRefresh_ = false;
    QJsonObject saved_;
};
}  // namespace desktop::readers
