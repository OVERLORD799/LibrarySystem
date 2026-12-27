#pragma once
#include "loans/contracts.hpp"
#include <string_view>

namespace library::loans {
inline const char* statusName(LoanStatus status) {
    switch (status) {
    case LoanStatus::borrowed: return "BORROWED";
    case LoanStatus::returned: return "RETURNED";
    case LoanStatus::cancelled: return "CANCELLED";
    }
    return nullptr;
}

inline std::optional<LoanStatus> parseStatus(std::string_view value) {
    for (auto status : {LoanStatus::borrowed, LoanStatus::returned, LoanStatus::cancelled}) {
        if (value == statusName(status)) { return status; }
    }
    return {};
}
}  // namespace library::loans
