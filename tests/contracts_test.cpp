#include "auth/contracts.hpp"
#include "books/contracts.hpp"
#include "readers/contracts.hpp"
#include "loans/contracts.hpp"
#include <type_traits>

using namespace library;
static_assert(std::is_abstract_v<auth::IAuthStore>);
static_assert(std::is_abstract_v<books::IBookStore>);
static_assert(std::is_abstract_v<readers::IReaderStore>);
static_assert(std::is_abstract_v<loans::ILoanStore>);
static_assert(std::is_constructible_v<loans::LoanService, loans::ILoanStore&>);
static_assert(!std::is_convertible_v<loans::AdminQuery, loans::MyQuery>);
static_assert(!std::is_copy_constructible_v<Result<std::unique_ptr<loans::ILoanTransaction>>>);
static_assert(std::is_same_v<decltype(&loans::LoanService::borrowBook),
    Result<loans::Loan> (loans::LoanService::*)(const Principal&, Id)>);

int main() {
    const Result<Id> result = Failure{ErrorCode::noAvailableCopy};
    return std::get<Failure>(result).code == ErrorCode::noAvailableCopy ? 0 : 1;
}
