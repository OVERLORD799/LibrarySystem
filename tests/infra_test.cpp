#include "infra/business_http.hpp"
#include "infra/odbc.hpp"
#include "library/validation.hpp"
#include <iostream>
#include <stdexcept>

using namespace library;
namespace {
void expect(bool value, const char* label) {
    if (!value) { throw std::runtime_error(label); }
}
template<class F> void invalid(F action) {
    try { action(); }
    catch (const Failure& error) {
        expect(error.code == ErrorCode::invalidArgument, "unexpected input error");
        return;
    }
    throw std::runtime_error("input accepted");
}
void unit() {
    expect(validText("甲📚", 3) && !validText("甲📚", 2), "UTF-16 length");
    expect(!validText(" \t　\n", 10) && !validText(std::string("a\0b", 3), 3) &&
           !validText("\xc0\x80", 4) && !validText("\xed\xa0\x80", 4), "invalid or blank text");
    expect(inspectText("　甲  乙　")->trimmed == "甲  乙", "trimmed keyword");
    expect(pageOffset({2147483647, 100}) == 214748364600LL, "large page");
    expect(http::bodyLimit("POST", "/api/copies/batch") == 655360 &&
           http::bodyLimit("PUT", "/api/copies/batch") == 16384 &&
           http::bodyLimit("POST", "/api/copies/batch/") == 16384, "per-request body limits");
    invalid([] { http::parseObject(R"({"items":[{"x":1,"x":2}]})"); });
    invalid([] { http::parseObject(R"({"x":1,"\u0078":2})"); });
    invalid([] { http::parseObject(std::string(5000, '[')); });
    invalid([] { http::positive(http::Json::parse("18446744073709551615")); });
    invalid([] { http::positive(1.0); });
    invalid([] { http::positive(32768, 32767); });
    invalid([] { http::fields(http::parseObject(R"({"a":1,"b":2})"), {"a"}); });
    expect(http::positive(32767, 32767) == 32767, "smallint");
    for (const long duplicate : {2601L, 2627L}) {
        const odbc::Failure error{odbc::Operation::statement, {{"23000", duplicate}}};
        expect(odbc::mapFailure(error, ErrorCode::duplicate).code == ErrorCode::duplicate &&
               odbc::mapFailure(error, ErrorCode::duplicateLoginName).code == ErrorCode::duplicateLoginName &&
               odbc::mapFailure(error, ErrorCode::noAvailableCopy).code == ErrorCode::noAvailableCopy,
               "contextual unique");
    }
    const odbc::Failure reference{odbc::Operation::statement, {{"23000", 547}}};
    expect(odbc::mapFailure(reference, ErrorCode::internalError, ErrorCode::inUse).code == ErrorCode::inUse &&
           odbc::mapFailure(reference, ErrorCode::internalError, ErrorCode::notFound).code == ErrorCode::notFound &&
           odbc::mapFailure(reference).code == ErrorCode::internalError, "foreign key context");
    for (const auto& [diagnostic, expected] : std::vector<std::pair<odbc::Diagnostic, odbc::Kind>>{
             {{"HYT00", 0}, odbc::Kind::timeout}, {{"40001", 1205}, odbc::Kind::deadlock},
             {{"08S01", 0}, odbc::Kind::unavailable}, {{"42000", 102}, odbc::Kind::internal}}) {
        const odbc::Failure problem{odbc::Operation::statement, {diagnostic}};
        expect(problem.kind() == expected && odbc::mapFailure(problem).code ==
               (expected == odbc::Kind::internal ? ErrorCode::internalError : ErrorCode::databaseUnavailable),
               "ODBC kind");
    }
    httplib::Response response;
    http::fail(response, ErrorCode::commitUnknown);
    expect(response.status == 503 && http::Json::parse(response.body)["error"]["code"] == "COMMIT_UNKNOWN",
           "uncertain commit");
}

void integration(const DatabaseConfig& config) {
    expect(config.name == L"LibrarySystem_Test_BusinessE2E" && config.server == L".\\SQLEXPRESS",
           "wrong fixture");
    odbc::Connection connection(config);
    {
        odbc::Statement guard(connection);
        guard.execute(LR"(SELECT COUNT(*) FROM sys.extended_properties WHERE class=0 AND
          ((name='LibrarySystemFixture' AND CONVERT(nvarchar(32),value)='business-businesse2e') OR
           (name='LibrarySystemSchema' AND CONVERT(nvarchar(32),value)='round2b')))");
        expect(guard.next() && guard.number(1) == 2, "incorrect markers");
    }
    const Instant stamp{std::chrono::milliseconds{1798732799123LL}};
    {
        odbc::Statement query(connection);
        query.bindBigInt(214748364600LL);
        query.bindInstant(stamp);
        query.bindOptionalText(std::nullopt, 120);
        query.bindOptionalAscii(std::nullopt, 13);
        query.bindText("读者📚", 4);
        query.execute(L"SELECT CAST(? / CAST(100 AS bigint) AS int),CONVERT(datetime2(3),?),"
                      L"CAST(? AS nvarchar(120)),CAST(? AS varchar(13)),CAST(? AS nvarchar(4)),"
                      L"CAST(NULL AS datetime2(3))");
        expect(query.next() && query.number(1) == 2147483646 && query.instant(2) == stamp &&
               !query.text(3) && !query.text(4) && query.text(5) == "读者📚" && !query.instant(6),
               "ODBC type roundtrip");
        query.finish();
    }
    for (int test = 0; test < 3; ++test) {
        try {
            odbc::Transaction transaction(connection);
            odbc::Statement query(connection);
            query.execute(test == 0 ?
                L"INSERT dbo.BookCategories(CategoryName) SELECT TOP(1) CategoryName FROM dbo.BookCategories" :
                test == 1 ? L"INSERT dbo.BookCopies(BookID,ShelfLocation) VALUES(-1,N'guard')" :
                L"THROW 51899, 'Controlled diagnostic', 1;");
            query.finish();
            throw std::runtime_error("missing database exception");
        } catch (const odbc::Failure& error) {
            const auto expected = test == 0 ? odbc::Kind::unique : test == 1 ? odbc::Kind::reference :
                                                                                 odbc::Kind::internal;
            expect(!error.diagnostics.empty() && error.kind() == expected, "live ODBC classification");
        }
    }
}
}  // namespace

int main(int argc, char** argv) {
    try {
        if (argc == 1) { unit(); }
        else if (argc == 2) { integration(loadConfig(argv[1]).database); }
        else { return 2; }
        std::cout << (argc == 1 ? "Input, diagnostics and HTTP" : "ODBC binding, SQLSTATE, rollback") << " PASS\n";
        return 0;
    } catch (const std::exception& e) {
        std::cerr << "Test failed at " << e.what() << '\n';
    } catch (...) { std::cerr << "Unexpected infrastructure exception\n"; }
    return 1;
}
