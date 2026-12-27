#include "books/csv.hpp"
#include <QJsonObject>
#include <iostream>
#include <stdexcept>

using desktop::books::parseCsv;
namespace {
const QByteArray header("BookID,Quantity,ShelfLocation");
const QByteArray bom("\xef\xbb\xbf");
void check(bool ok, const char* message) {
    if (!ok) { throw std::runtime_error(message); }
}
void invalid(const QByteArray& csv, int line) {
    const auto result = parseCsv(csv);
    if (result.ok() || result.errorLine != line || !result.items.isEmpty()) {
        throw std::runtime_error("invalid file accepted or wrong source line");
    }
}

void exercise() {
    for (const auto& prefix : {QByteArray{}, bom}) {
        for (const auto& eol : {QByteArray("\r\n"), QByteArray("\n")}) {
            const auto base = prefix + header + eol + "1,600,\"甲,馆\"\"三楼\"\""
                              + eol + "A-1\"" + eol + "\"0002\",400,教室 📚";
            for (const auto& suffix : {QByteArray{}, eol}) {
                const auto result = parseCsv(base + suffix);
                check(result.ok() && result.items.size() == 2, "UTF-8 and record count");
                const auto first = result.items[0].toObject();
                const auto last = result.items[1].toObject();
                check(first["bookId"].toInt() == 1 && first["quantity"].toInt() == 600 &&
                      first["sourceLine"].toInt() == 2 &&
                      first["shelfLocation"].toString().toUtf8() == "甲,馆\"三楼\"" + eol + "A-1",
                      "quoted comma, escaped quote and embedded newline");
                check(last["bookId"].toInt() == 2 && last["quantity"].toInt() == 400 &&
                      last["sourceLine"].toInt() == 4 && last["shelfLocation"].toString() == "教室 📚",
                      "second record line/Unicode");
            }
            invalid(base + eol + "2,1,X", 5);
            invalid(base + eol + eol, 5);
            invalid(base + eol + "1,1,\"", 5);
        }
    }
    invalid({}, 1);
    invalid(header, 2);
    invalid(bom + bom + header + "\n1,1,甲", 1);
    invalid("BookID,Location,Quantity\n1,1,X", 1);
    invalid(header + "\n1,2", 2);
    invalid(header + "\r1,1,A", 1);
    invalid(header + "\n1,1,架,2", 2);
    invalid(header + "\n1,1,\"甲\n乙\n丙", 2);
    invalid(header + "\n1,1,\"甲\"x", 2);
    invalid(header + "\n1,1,甲\"", 2);
    invalid(header + "\n1,1,A\n\n1,1,B", 3);
    invalid(header + "\n1,1,A\n1,1,\xC0\xA0", 3);
    invalid(header + "\n1,1,A\n1,1," + QByteArray("x\0", 2), 3);
    invalid(header + "\n2147483648,1,C", 2);
    invalid(header + "\n0,1,C", 2);
    invalid(header + "\n1,-1,C", 2);
    invalid(header + "\n1,1.0,C", 2);
    invalid(header + "\n1,1001,C", 2);
    invalid(header + "\n1,1, 　", 2);
    invalid(header + "\n1,1," + QByteArray(79, 'x') + "📚", 2);
    const auto valid = parseCsv(header + "\n2147483647,1000," + QByteArray(78, 'x') + "📚");
    check(valid.ok() && valid.items.size() == 1 && valid.items[0].toObject()["bookId"] == 2147483647,
          "id, quantity and UTF-16 boundaries");
}
}  // namespace

int main() {
    try {
        exercise();
        std::cout << "PASS UT-03/04 CSV syntax, encoding, line numbers and capacity\n";
        return 0;
    } catch (const std::exception& error) {
        std::cerr << "FAILED " << error.what() << '\n';
        return 1;
    }
}
