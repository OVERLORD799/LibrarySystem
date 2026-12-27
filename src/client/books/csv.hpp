#pragma once
#include <QByteArray>
#include <QJsonArray>
#include <QString>

namespace desktop::books {
struct CsvResult {
    QJsonArray items;
    int errorLine = 0;
    QString error;
    bool ok() const { return error.isEmpty(); }
};

CsvResult parseCsv(const QByteArray& bytes);
}  // namespace desktop::books
