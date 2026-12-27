#include "loans/loan_handler.hpp"
#include "loans/loan_status.hpp"
#include "infra/business_http.hpp"

namespace library::loans {
namespace {
using http::Json;
using http::Request;
using http::Response;
using http::Permission;

Filters filters(const Request& request) {
    Filters value{http::paging(request), http::optionalId(request, "bookId"),
                  http::optionalId(request, "copyId"), {}};
    if (request.has_param("status")) {
        value.status = parseStatus(request.get_param_value("status"));
        if (!value.status) { http::invalid(); }
    }
    return value;
}

Json encodeLoan(const Loan& loan) {
    return {{"loanId", loan.loanId}, {"readerId", loan.readerId}, {"readerNumber", loan.readerNumber},
            {"displayName", loan.displayName}, {"currentReaderCategoryName", loan.currentReaderCategoryName},
            {"bookId", loan.bookId}, {"title", loan.title}, {"bookCategoryName", loan.bookCategoryName},
            {"copyId", loan.copyId}, {"status", statusName(loan.status)},
            {"borrowedAt", http::utcText(loan.terms.borrowedAt)}, {"dueAt", http::utcText(loan.terms.dueAt)},
            {"readerCategorySnapshot", loan.terms.readerCategorySnapshot},
            {"borrowPeriodDaysSnapshot", loan.terms.borrowPeriodDaysSnapshot}, {"isOverdue", loan.isOverdue},
            {"returnedAt", loan.returnedAt ? Json(http::utcText(*loan.returnedAt)) : Json(nullptr)},
            {"cancelledAt", loan.cancelledAt ? Json(http::utcText(*loan.cancelledAt)) : Json(nullptr)}};
}

Json encodePage(const Page<Loan>& value) { return http::page(value, encodeLoan); }
}  // namespace

void LoanHandler::registerRoutes(httplib::Server& server) const {
    http::route(server, auth_, "GET", "/api/loans", Permission::reader, false,
        {"page", "pageSize", "bookId", "copyId", "status", "includeCancelled"},
        [this](const Principal& actor, const Request& request, const Json&, Response& response) {
            const MyQuery query{filters(request), http::optionalBool(request, "includeCancelled").value_or(false)};
            http::respond(response, service_.listMyLoans(actor, query), encodePage);
        });
    http::route(server, auth_, "POST", "/api/loans", Permission::reader, true, {},
        [this](const Principal& actor, const Request&, const Json& body, Response& response) {
            http::fields(body, {"bookId"});
            http::respond(response, service_.borrowBook(actor, http::positive(body.at("bookId"))), encodeLoan, 201);
        });
    http::route(server, auth_, "GET", "/api/loans/:loanId", Permission::reader, false, {},
        [this](const Principal& actor, const Request& request, const Json&, Response& response) {
            http::respond(response, service_.getMyLoan(actor, http::pathId(request, "loanId")), encodeLoan);
        });
    http::route(server, auth_, "DELETE", "/api/loans/:loanId", Permission::reader, false, {},
        [this](const Principal& actor, const Request& request, const Json&, Response& response) {
            http::respond(response, service_.cancelLoan(actor, http::pathId(request, "loanId")), encodeLoan);
        });
    http::route(server, auth_, "POST", "/api/loans/:loanId/return", Permission::reader, false, {},
        [this](const Principal& actor, const Request& request, const Json&, Response& response) {
            http::respond(response, service_.returnLoan(actor, http::pathId(request, "loanId")), encodeLoan);
        });
    http::route(server, auth_, "GET", "/api/admin/loans", Permission::admin, false,
        {"page", "pageSize", "readerId", "bookId", "copyId", "status"},
        [this](const Principal& actor, const Request& request, const Json&, Response& response) {
            const AdminQuery query{filters(request), http::optionalId(request, "readerId")};
            http::respond(response, service_.listAllLoans(actor, query), encodePage);
        });
    http::route(server, auth_, "GET", "/api/admin/loans/:loanId", Permission::admin, false, {},
        [this](const Principal& actor, const Request& request, const Json&, Response& response) {
            http::respond(response, service_.getAnyLoan(actor, http::pathId(request, "loanId")), encodeLoan);
        });
}
}  // namespace library::loans
