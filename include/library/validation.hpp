#pragma once
#include "library/domain.hpp"
#include <string_view>

namespace library {
inline bool isAdmin(const Principal& actor) {
    return actor.accountId > 0 && actor.role == Role::admin && !actor.readerId;
}
inline bool isReader(const Principal& actor) {
    return actor.accountId > 0 && actor.role == Role::reader && actor.readerId.value_or(0) > 0;
}
inline bool validPage(const PageRequest& request) {
    return request.page >= 1 && request.pageSize >= 1 && request.pageSize <= 100;
}
inline std::int64_t pageOffset(const PageRequest& request) {
    return (static_cast<std::int64_t>(request.page) - 1) * request.pageSize;
}

// UTF-8 只遍历一次。记录两端非空白范围及 SQL Server nvarchar 的 UTF-16 码元数。
struct TextInfo {
    std::size_t units{};
    std::string_view trimmed;
};
inline std::optional<TextInfo> inspectText(std::string_view value) {
    std::size_t units = 0, first = value.size(), last = value.size();
    for (std::size_t i = 0; i < value.size();) {
        const auto begin = i;
        const auto lead = static_cast<unsigned char>(value[i++]);
        if (lead == 0 || (lead >= 0x80 && lead < 0xc2) || lead > 0xf4) { return {}; }
        const int extra = lead < 0x80 ? 0 : lead < 0xe0 ? 1 : lead < 0xf0 ? 2 : 3;
        unsigned point = extra ? lead & (0x7f >> (extra + 1)) : lead;
        for (int n = 0; n < extra; ++n) {
            if (i == value.size()) { return {}; }
            const auto next = static_cast<unsigned char>(value[i++]);
            if ((next & 0xc0) != 0x80) { return {}; }
            point = (point << 6) | (next & 0x3f);
        }
        if ((extra == 2 && point < 0x800) || (extra == 3 && point < 0x10000) ||
            (point >= 0xd800 && point <= 0xdfff) || point > 0x10ffff) { return {}; }
        units += point > 0xffff ? 2 : 1;
        const bool space = (point >= 9 && point <= 13) || point == 0x20 || point == 0x85 ||
            point == 0xa0 || point == 0x1680 || (point >= 0x2000 && point <= 0x200a) ||
            point == 0x2028 || point == 0x2029 || point == 0x202f || point == 0x205f ||
            point == 0x3000 || point == 0xfeff;
        if (!space) {
            if (first == value.size()) { first = begin; }
            last = i;
        }
    }
    return TextInfo{units, value.substr(first, last - first)};
}
inline bool validText(std::string_view value, std::size_t maxUnits) {
    const auto info = inspectText(value);
    return info && !info->trimmed.empty() && info->units <= maxUnits;
}
inline bool validList(const ListQuery& query) {
    return validPage(query.paging) && (!query.keyword || validText(*query.keyword, 200));
}
}  // namespace library
