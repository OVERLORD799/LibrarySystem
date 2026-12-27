"""E2E-H. Invoke inside Integration's running auth_clock_server, never a business database."""


def verify_expiration(run):
    if run.db != "LibrarySystem_Test_Integration":
        raise AssertionError("controlled auth clock requires integration fixture")
    run.set_mode("normal")
    data = {"loginName": "0001"}
    data["password"] = run.inputs["0001"]
    first = run.call("/api/auth/login", 200, data)["accessToken"]
    second = run.call("/api/auth/login", 200, data)["accessToken"]
    if first == second:
        raise AssertionError("independent sessions required")
    run.set_mode("almost")
    run.call("/api/health", 200, key=first)
    run.call("/api/health", 200, key=second)
    run.set_mode("exact")
    run.call("/api/health", 401, key=first, code="UNAUTHENTICATED")
    run.call("/api/auth/logout", 401, key=second, code="UNAUTHENTICATED")
    run.set_mode("expired")
    run.call("/api/auth/logout", 401, key=first, code="UNAUTHENTICATED")
    run.call("/api/health", 401, key=second, code="UNAUTHENTICATED")
    run.passed("E2E-H READER absolute expiry, two sessions, health/logout at 7199999/7200000/7200001 ms")
