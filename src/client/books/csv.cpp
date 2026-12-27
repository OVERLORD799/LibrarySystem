#include "books/csv.hpp"
#include <QJsonObject>
#include <QStringList>

namespace desktop::books {
namespace {
int positive(const QString& field) {
    const auto value = field.trimmed();
    for (const auto c : value) {
        if (c < '0' || c > '9') { return 0; }
    }
    bool ok = false;
    const int parsed = value.toInt(&ok);
    return ok && parsed > 0 ? parsed : 0;
}

QString appendRecord(CsvResult& result, const QStringList& fields, int line, int& total) {
    if (line == 1) {
        if (fields != QStringList{"BookID", "Quantity", "ShelfLocation"}) {
            return "表头应为 BookID,Quantity,ShelfLocation，请核对顺序与拼写。";
        }
        return {};
    }
    if (fields.size() == 1 && fields.first().isEmpty()) { return "数据中包含空记录。"; }
    if (fields.size() != 3) { return "每条记录必须包含书目编号、数量和存放位置三列。"; }
    const int id = positive(fields[0]);
    const int count = positive(fields[1]);
    if (!id) { return "BookID 必须为正整数。"; }
    if (!count) { return "Quantity 必须为正整数。"; }
    if (count > 1000 - total) { return "单批新增总数不能超过 1000 册。"; }
    const auto& place = fields[2];
    if (place.trimmed().isEmpty() || place.size() > 80) {
        return "ShelfLocation 不可空白，最长 80 个 UTF-16 码元。";
    }
    total += count;
    result.items.append(QJsonObject{{"bookId", id}, {"quantity", count}, {"shelfLocation", place},
                                    {"sourceLine", line}});
    return {};
}

CsvResult error(int line, const QString& message) {
    return {{}, line, message};
}
}  // namespace

CsvResult parseCsv(const QByteArray& bytes) {
    // 先验证原始字节。禁止 QString 的替换字符掩盖无效编码，也不接受第二个文件头。
    if (!bytes.isValidUtf8() || bytes.contains('\0')) {
        int line = 1;
        for (const auto& part : bytes.split('\n')) {
            if (!part.isValidUtf8() || part.contains('\0')) { break; }
            ++line;
        }
        return error(line, "请使用 UTF-8 编码的文本文件，内容不能包含空字符。");
    }
    const auto text = QString::fromUtf8(bytes);  // 自动识别开头的一个 UTF-8 BOM。
    if (text.isEmpty()) { return error(1, "文件为空，请选择包含表头和馆藏记录的 CSV 文件。"); }

    enum class State { start, plain, quoted, closed };
    auto state = State::start;
    int physical = 1, recordLine = 1, total = 0;
    QString field;
    QStringList fields;
    CsvResult result;
    auto endField = [&] {
        fields.append(field);
        field.clear();
        state = State::start;
    };
    auto endRecord = [&] {
        endField();
        const auto message = appendRecord(result, fields, recordLine, total);
        fields.clear();
        return message;
    };
    for (qsizetype i = 0; i < text.size(); ++i) {
        const auto ch = text.at(i);
        const bool crlf = ch == '\r' && i + 1 < text.size() && text.at(i + 1) == '\n';
        if (ch == '\r' && !crlf) { return error(recordLine, "请使用 LF 或 CRLF 换行。"); }
        if (ch == '\n' || crlf) {
            if (state == State::quoted) {
                field += crlf ? "\r\n" : "\n";
            } else {
                const auto message = endRecord();
                if (!message.isEmpty()) { return error(recordLine, message); }
                recordLine = physical + 1;
            }
            if (crlf) { ++i; }
            ++physical;
        } else if (ch == '"') {
            switch (state) {
            case State::start: state = State::quoted; break;
            case State::quoted: state = State::closed; break;
            case State::closed: field += '"'; state = State::quoted; break;
            case State::plain: return error(recordLine, "字段中间出现未转义的双引号。");
            }
        } else if (ch == ',' && state != State::quoted) {
            endField();
            if (fields.size() >= 3) { return error(recordLine, "列数超过三列，含逗号的值应加双引号。"); }
        } else {
            if (state == State::closed) { return error(recordLine, "双引号闭合后应为逗号或换行。"); }
            if (state == State::start) { state = State::plain; }
            field += ch;
        }
    }
    if (state == State::quoted) { return error(recordLine, "双引号未闭合。"); }
    if (state != State::start || !fields.isEmpty()) {
        const auto message = endRecord();
        if (!message.isEmpty()) { return error(recordLine, message); }
    }
    if (result.items.isEmpty()) { return error(2, "请在表头下方填写至少一条馆藏记录。"); }
    return result;
}
}  // namespace desktop::books
