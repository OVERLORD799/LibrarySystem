#pragma once
#include <QJsonArray>
#include <QJsonObject>

namespace desktop::books {
enum class Resource { category, book, copy };

// 仅显式新建可使用 id=0。列表选中项及详情中的 ID 都必须为正整数。
struct Target {
    Resource resource;
    int id = 0;
    int parentBookId = 0;

    static Target fromSelection(Resource, const QJsonObject&);
    QString path() const;
    bool acceptsDetail(int status, const QJsonObject& row) const;
    bool acceptsWrite(int status, const QJsonObject& row, const QJsonObject& input) const;
};

bool validRecord(Resource, const QJsonObject&);
bool validCopyBatch(int status, const QJsonObject& response, const QJsonArray& inputs);
}  // namespace desktop::books
