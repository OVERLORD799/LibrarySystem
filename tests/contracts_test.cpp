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

static_assert(auth::SessionRegistry::lifetime == std::chrono::minutes{120});
static_assert(!std::is_copy_constructible_v<auth::SessionRegistry>);
static_assert(std::is_same_v<decltype(auth::Session::expiresAt), Instant>);
static_assert(std::is_same_v<decltype(auth::AccountRecord::passwordHash), std::optional<auth::PasswordHash>>);
static_assert(std::is_same_v<decltype(Principal::readerId), std::optional<Id>>);
static_assert(std::is_constructible_v<readers::ReaderService, readers::IReaderStore&, auth::AuthService&>);
static_assert(std::is_same_v<decltype(&readers::IReaderStore::insertReaderWithAccount),
    Result<readers::Reader> (readers::IReaderStore::*)(const Principal&, const readers::ReaderInput&, const auth::PasswordHash&)>);
static_assert(std::is_same_v<decltype(&readers::ReaderService::createReader),
    Result<readers::Reader> (readers::ReaderService::*)(const Principal&, const readers::ReaderCreate&)>);
static_assert(!std::is_convertible_v<readers::ReaderCreate, readers::ReaderInput>);
static_assert(std::is_same_v<decltype(readers::ReaderCategoryInput::maxBorrowCount), std::int16_t>);
static_assert(std::is_same_v<decltype(readers::ReaderCategoryInput::borrowPeriodDays), std::int16_t>);
static_assert(std::is_same_v<decltype(books::BookInput::isbn), std::optional<std::string>>);
static_assert(books::CopyBatchRequest::maxCopies == 1000);
static_assert(std::is_same_v<decltype(&books::IBookStore::processBatch),
    Result<books::BatchOutcome> (books::IBookStore::*)(const Principal&, const books::CopyBatchRequest&)>);
static_assert(std::is_same_v<decltype(books::CopyBatchRequest::items), std::vector<books::CopyBatchItem>>);
static_assert(std::is_same_v<decltype(Failure::issues), std::vector<BatchIssue>>);
static_assert(loans::cancellationWindow == std::chrono::seconds{600});
static_assert(std::is_same_v<decltype(loans::LoanTerms::dueAt), Instant>);
static_assert(std::is_same_v<decltype(loans::LoanTerms::borrowPeriodDaysSnapshot), std::int16_t>);
static_assert(std::is_same_v<decltype(loans::LoanTerms::readerCategorySnapshot), std::string>);
static_assert(std::is_same_v<decltype(loans::Loan::currentReaderCategoryName), std::string>);
static_assert(std::is_same_v<decltype(loans::Loan::returnedAt), std::optional<Instant>>);
static_assert(std::is_same_v<decltype(loans::Loan::cancelledAt), std::optional<Instant>>);
static_assert(std::is_same_v<decltype(loans::Loan::isOverdue), bool>);
static_assert(std::is_same_v<decltype(&loans::ILoanTransaction::lockReaderRule),
    Result<loans::ReaderRule> (loans::ILoanTransaction::*)(Id)>);
static_assert(std::is_same_v<decltype(&loans::ILoanTransaction::insertLoan),
    Result<loans::Loan> (loans::ILoanTransaction::*)(Id, Id, const loans::LoanTerms&)>);

int main() {
    const Result<Id> result = Failure{ErrorCode::noAvailableCopy};
    return std::get<Failure>(result).code == ErrorCode::noAvailableCopy ? 0 : 1;
}
