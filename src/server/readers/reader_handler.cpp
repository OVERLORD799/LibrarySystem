#include "readers/reader_handler.hpp"
#include "infra/business_http.hpp"

namespace library::readers {
namespace {
using http::Json;
using http::Request;
using http::Response;
constexpr auto admin = http::Permission::admin;
constexpr char categories[] = "/api/reader-categories";
constexpr char categoryPath[] = "/api/reader-categories/:readerCategoryId";
constexpr char profiles[] = "/api/readers";
constexpr char readerPath[] = "/api/readers/:readerId";

ReaderCategoryInput rules(const Json& data) {
    http::fields(data, {"categoryName", "maxBorrowCount", "borrowPeriodDays"});
    return {http::string(data.at("categoryName")),
            static_cast<std::int16_t>(http::positive(data.at("maxBorrowCount"), 32767)),
            static_cast<std::int16_t>(http::positive(data.at("borrowPeriodDays"), 32767))};
}

ReaderInput profile(const Json& data, bool create) {
    if (create) {
        http::fields(data, {"readerNumber", "displayName", "readerCategoryId", "isActive", "initialPassword"});
    } else {
        http::fields(data, {"readerNumber", "displayName", "readerCategoryId", "isActive"});
    }
    return {http::string(data.at("readerNumber")), http::string(data.at("displayName")),
            http::positive(data.at("readerCategoryId")), http::boolean(data.at("isActive"))};
}

Json categoryJson(const ReaderCategory& category) {
    return {{"readerCategoryId", category.readerCategoryId}, {"categoryName", category.rules.categoryName},
            {"maxBorrowCount", category.rules.maxBorrowCount}, {"borrowPeriodDays", category.rules.borrowPeriodDays}};
}
Json readerJson(const Reader& profile) {
    return {{"readerId", profile.readerId}, {"readerNumber", profile.reader.readerNumber},
            {"displayName", profile.reader.displayName}, {"readerCategoryId", profile.reader.readerCategoryId},
            {"isActive", profile.reader.isActive}, {"currentReaderCategoryName", profile.currentReaderCategoryName},
            {"loginName", profile.loginName}};
}
}  // namespace

void ReaderHandler::registerRoutes(httplib::Server& server) const {
    http::route(server, auth_, "GET", categories, admin, false, {"page", "pageSize", "keyword"},
        [this](const Principal& actor, const Request& request, const Json&, Response& response) {
            const ListQuery query{http::paging(request), http::keyword(request)};
            http::respond(response, service_.listReaderCategories(actor, query),
                          [](const Page<ReaderCategory>& page) { return http::page(page, categoryJson); });
        });
    http::route(server, auth_, "POST", categories, admin, true, {},
        [this](const Principal& actor, const Request&, const Json& body, Response& response) {
            http::respond(response, service_.createReaderCategory(actor, rules(body)), categoryJson, 201);
        });
    http::route(server, auth_, "GET", categoryPath, admin, false, {},
        [this](const Principal& actor, const Request& request, const Json&, Response& response) {
            const auto id = http::pathId(request, "readerCategoryId");
            http::respond(response, service_.getReaderCategory(actor, id), categoryJson);
        });
    http::route(server, auth_, "PUT", categoryPath, admin, true, {},
        [this](const Principal& actor, const Request& request, const Json& body, Response& response) {
            const auto id = http::pathId(request, "readerCategoryId");
            http::respond(response, service_.updateReaderCategory(actor, id, rules(body)), categoryJson);
        });
    http::route(server, auth_, "DELETE", categoryPath, admin, false, {},
        [this](const Principal& actor, const Request& request, const Json&, Response& response) {
            http::respond(response, service_.deleteReaderCategory(actor, http::pathId(request, "readerCategoryId")));
        });
    http::route(server, auth_, "GET", profiles, admin, false,
        {"page", "pageSize", "keyword", "readerCategoryId", "isActive"},
        [this](const Principal& actor, const Request& request, const Json&, Response& response) {
            const ReaderQuery query{{http::paging(request), http::keyword(request)},
                                    http::optionalId(request, "readerCategoryId"),
                                    http::optionalBool(request, "isActive")};
            http::respond(response, service_.listReaders(actor, query),
                          [](const Page<Reader>& page) { return http::page(page, readerJson); });
        });
    http::route(server, auth_, "POST", profiles, admin, true, {},
        [this](const Principal& actor, const Request&, const Json& body, Response& response) {
            const ReaderCreate input{profile(body, true), http::string(body.at("initialPassword"))};
            http::respond(response, service_.createReader(actor, input), readerJson, 201);
        });
    http::route(server, auth_, "GET", readerPath, admin, false, {},
        [this](const Principal& actor, const Request& request, const Json&, Response& response) {
            http::respond(response, service_.getReader(actor, http::pathId(request, "readerId")), readerJson);
        });
    http::route(server, auth_, "PUT", readerPath, admin, true, {},
        [this](const Principal& actor, const Request& request, const Json& body, Response& response) {
            const auto id = http::pathId(request, "readerId");
            http::respond(response, service_.updateReader(actor, id, profile(body, false)), readerJson);
        });
    http::route(server, auth_, "DELETE", readerPath, admin, false, {},
        [this](const Principal& actor, const Request& request, const Json&, Response& response) {
            http::respond(response, service_.deleteReader(actor, http::pathId(request, "readerId")));
        });
}
}  // namespace library::readers
