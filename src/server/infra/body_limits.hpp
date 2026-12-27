#pragma once
#include <cstddef>
#include <string_view>

namespace library::http {
inline constexpr std::size_t maxBody = 16384;
inline constexpr std::size_t maxBatchBody = 655360;
inline constexpr std::size_t bodyLimit(std::string_view method, std::string_view path) {
    return method == "POST" && path == "/api/copies/batch" ? maxBatchBody : maxBody;
}
}  // namespace library::http
