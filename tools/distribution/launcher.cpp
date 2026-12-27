#include "infra/config.hpp"
#include <winsock2.h>
#include <windows.h>
#include <bcrypt.h>
#include <iphlpapi.h>
#include <winhttp.h>
#include <array>
#include <filesystem>
#include <iostream>
#include <memory>
#include <string>
#include <string_view>
#include <type_traits>
#include <vector>

namespace {
namespace fs = std::filesystem;

enum Code {
    success = 0, arguments = 2, configuration = 3, driver = 4, occupied = 5,
    unavailable = 6, incomplete = 7, changed = 8, ownership = 9, closeClient = 10,
    startup = 11, busy = 12
};

const wchar_t* message(Code error) {
    switch (error) {
    case success: return L"本目录的服务已停止，或原本就没有运行。";
    case arguments: return L"参数应为 [--server-only | --stop] [--quiet]。";
    case configuration: return L"无法读取 config\\server.json。请检查文件、JSON 格式、端口及数据库设置。";
    case driver: return L"未找到 64 位 ODBC Driver 18 for SQL Server，请安装后重试。";
    case occupied: return L"端口已被占用。本程序不会接管已有监听，请修改 config\\server.json 中的 http.port。";
    case unavailable: return L"数据库尚未就绪。请检查 SQL Server 服务、实例名、库名、是否已恢复匹配版本的备份和当前 Windows 用户的读写权限。";
    case incomplete: return L"程序或依赖不完整，请将整个程序目录重新解压到新位置。";
    case changed: return L"配置已改变。请先退出客户端、运行“停止服务”，再重新启动。";
    case ownership: return L"无法确认进程归属，已取消操作。请从原目录、原 Windows 用户会话重试。";
    case closeClient: return L"请先退出当前目录的客户端，稍后重试。";
    case busy: return L"已有启动或停止操作正在进行，请稍后重试。";
    default: return L"启动或停止失败。请检查运行库、文件权限和本地服务端口。";
    }
}

struct CloseHandleOnExit { void operator()(HANDLE handle) const { CloseHandle(handle); } };
struct CloseHttpOnExit { void operator()(HINTERNET handle) const { WinHttpCloseHandle(handle); } };
using Handle = std::unique_ptr<void, CloseHandleOnExit>;
using Http = std::unique_ptr<void, CloseHttpOnExit>;
using Digest = std::array<UCHAR, 32>;

Digest digest(const std::wstring& text) {
    Digest result{};
    if (BCryptHash(BCRYPT_SHA256_ALG_HANDLE, nullptr, 0,
                   reinterpret_cast<PUCHAR>(const_cast<wchar_t*>(text.data())),
                   static_cast<ULONG>(text.size() * sizeof(wchar_t)), result.data(),
                   static_cast<ULONG>(result.size())) != 0) { throw startup; }
    return result;
}

std::wstring installationKey(const fs::path& root) {
    constexpr wchar_t hex[] = L"0123456789abcdef";
    std::wstring key = L"Local\\LibrarySystem.";
    for (auto byte : digest(root.native())) {
        key += hex[byte >> 4];
        key += hex[byte & 15];
    }
    return key;
}

library::ServerConfig checkedConfig(const fs::path& path) {
    try { return library::loadConfig(path); }
    catch (...) { throw configuration; }
}

Digest settingsKey(const library::ServerConfig& config) {
    const auto& db = config.database;
    return digest(db.server + L"\n" + db.name + L"\n" + std::to_wstring(config.port)
                  + L"\n" + std::to_wstring(db.timeoutSeconds)
                  + (db.trustServerCertificate ? L"T" : L"F"));
}

void verifyDriver() {
    wchar_t status[32]{};
    DWORD bytes = sizeof(status);
    if (RegGetValueW(HKEY_LOCAL_MACHINE, L"SOFTWARE\\ODBC\\ODBCINST.INI\\ODBC Drivers",
                     L"ODBC Driver 18 for SQL Server", RRF_RT_REG_SZ, nullptr,
                     status, &bytes) != ERROR_SUCCESS || _wcsicmp(status, L"Installed") != 0) {
        throw driver;
    }
}

// A mapping is kept alive only by its launcher and the one child that inherits it.
// No PID file, editable state, process-name search or port-based termination.
struct Record {
    DWORD pid;
    FILETIME created;
    HANDLE inherited;
    Digest settings;
};

FILETIME creationTime(HANDLE process) {
    FILETIME created{}, exited{}, kernel{}, user{};
    if (!GetProcessTimes(process, &created, &exited, &kernel, &user)) { throw ownership; }
    return created;
}

struct Child {
    Handle process;
    Digest settings{};
    DWORD pid = 0;
};

Child existing(const std::wstring& name, const fs::path& executable, bool forStop) {
    Handle mapping(OpenFileMappingW(FILE_MAP_READ, FALSE, name.c_str()));
    if (!mapping) {
        if (GetLastError() == ERROR_FILE_NOT_FOUND) { return {}; }
        throw ownership;
    }
    auto* data = static_cast<Record*>(MapViewOfFile(mapping.get(), FILE_MAP_READ, 0, 0, sizeof(Record)));
    if (!data) { throw ownership; }
    const auto record = *data;
    UnmapViewOfFile(data);
    Handle process(OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION | PROCESS_DUP_HANDLE
                               | SYNCHRONIZE | (forStop ? PROCESS_TERMINATE : 0), FALSE, record.pid));
    if (!process) { throw ownership; }
    HANDLE remote = nullptr;
    if (!DuplicateHandle(process.get(), record.inherited, GetCurrentProcess(), &remote,
                         0, FALSE, DUPLICATE_SAME_ACCESS)) { throw ownership; }
    Handle proof(remote);
    const auto created = creationTime(process.get());
    wchar_t image[32768]{};
    DWORD length = ARRAYSIZE(image);
    if (!CompareObjectHandles(mapping.get(), proof.get())
        || CompareFileTime(&created, &record.created) != 0
        || !QueryFullProcessImageNameW(process.get(), 0, image, &length)
        || !fs::equivalent(image, executable)) { throw ownership; }
    return {std::move(process), record.settings, record.pid};
}

void stop(HANDLE process) {
    if (WaitForSingleObject(process, 0) == WAIT_OBJECT_0) { return; }
    if (!TerminateProcess(process, 0) || WaitForSingleObject(process, 5000) != WAIT_OBJECT_0) {
        throw startup;
    }
}

Child launch(const std::wstring& name, const fs::path& executable,
             const std::wstring& options, const Digest& settings) {
    SECURITY_ATTRIBUTES security{sizeof(SECURITY_ATTRIBUTES), nullptr, TRUE};
    Handle mapping(CreateFileMappingW(INVALID_HANDLE_VALUE, &security, PAGE_READWRITE,
                                      0, sizeof(Record), name.c_str()));
    if (!mapping || GetLastError() == ERROR_ALREADY_EXISTS) { throw ownership; }

    // Only this mapping handle may cross the process boundary.
    SIZE_T size = 0;
    InitializeProcThreadAttributeList(nullptr, 1, 0, &size);
    std::vector<BYTE> storage(size);
    STARTUPINFOEXW info{};
    info.StartupInfo.cb = sizeof(info);
    info.lpAttributeList = reinterpret_cast<LPPROC_THREAD_ATTRIBUTE_LIST>(storage.data());
    if (!InitializeProcThreadAttributeList(info.lpAttributeList, 1, 0, &size)) { throw startup; }
    std::unique_ptr<std::remove_pointer_t<LPPROC_THREAD_ATTRIBUTE_LIST>, decltype(&DeleteProcThreadAttributeList)>
        attributes(info.lpAttributeList, DeleteProcThreadAttributeList);
    HANDLE inherited = mapping.get();
    if (!UpdateProcThreadAttribute(attributes.get(), 0, PROC_THREAD_ATTRIBUTE_HANDLE_LIST,
                                   &inherited, sizeof(inherited), nullptr, nullptr)) { throw startup; }

    auto command = L"\"" + executable.native() + L"\" " + options;
    PROCESS_INFORMATION spawned{};
    if (!CreateProcessW(executable.c_str(), command.data(), nullptr, nullptr, TRUE,
                        EXTENDED_STARTUPINFO_PRESENT | CREATE_SUSPENDED | CREATE_NO_WINDOW,
                        nullptr, executable.parent_path().c_str(), &info.StartupInfo, &spawned)) {
        throw incomplete;
    }
    Handle process(spawned.hProcess), thread(spawned.hThread);
    try {
        const Record record{spawned.dwProcessId, creationTime(process.get()), inherited, settings};
        auto* data = static_cast<Record*>(MapViewOfFile(mapping.get(), FILE_MAP_WRITE, 0, 0, sizeof(Record)));
        if (!data) { throw startup; }
        *data = record;
        UnmapViewOfFile(data);
        if (ResumeThread(thread.get()) == DWORD(-1)) { throw startup; }
    } catch (...) {
        stop(process.get());
        throw;
    }
    return {std::move(process), settings, spawned.dwProcessId};
}

// Inspect only the IPv4 listener needed by the application, never send to an unknown port owner.
bool listening(int port, DWORD expectedPid) {
    DWORD size = 0;
    std::vector<BYTE> buffer;
    for (int attempt = 0; attempt < 4; ++attempt) {
        const auto result = GetExtendedTcpTable(buffer.data(), &size, FALSE, AF_INET,
                                                TCP_TABLE_OWNER_PID_LISTENER, 0);
        if (result == ERROR_INSUFFICIENT_BUFFER) { buffer.resize(size); continue; }
        if (result != NO_ERROR || buffer.empty()) { throw startup; }
        auto* table = reinterpret_cast<MIB_TCPTABLE_OWNER_PID*>(buffer.data());
        bool owned = false;
        for (DWORD index = 0; index < table->dwNumEntries; ++index) {
            const auto& row = table->table[index];
            if (ntohs(static_cast<u_short>(row.dwLocalPort)) != port) { continue; }
            if (row.dwLocalAddr != htonl(INADDR_LOOPBACK) && row.dwLocalAddr != INADDR_ANY) { continue; }
            if (!expectedPid || row.dwOwningPid != expectedPid || row.dwLocalAddr == INADDR_ANY) {
                throw occupied;
            }
            owned = true;
        }
        return owned;
    }
    throw startup;
}

void checkHealth(int port, int timeout) {
    Http session(WinHttpOpen(L"LibraryLauncher", WINHTTP_ACCESS_TYPE_NO_PROXY, nullptr, nullptr, 0));
    if (!session || !WinHttpSetTimeouts(session.get(), 1000, 1500, 1500, (timeout + 3) * 1000)) {
        throw startup;
    }
    Http connection(WinHttpConnect(session.get(), L"127.0.0.1", static_cast<INTERNET_PORT>(port), 0));
    if (!connection) { throw startup; }
    Http request(WinHttpOpenRequest(connection.get(), L"GET", L"/api/health",
                                    nullptr, nullptr, nullptr, 0));
    DWORD redirect = WINHTTP_OPTION_REDIRECT_POLICY_NEVER, status = 0, size = sizeof(status);
    if (!request || !WinHttpSetOption(request.get(), WINHTTP_OPTION_REDIRECT_POLICY, &redirect, sizeof(redirect))
        || !WinHttpSendRequest(request.get(), nullptr, 0, nullptr, 0, 0, 0)
        || !WinHttpReceiveResponse(request.get(), nullptr)
        || !WinHttpQueryHeaders(request.get(), WINHTTP_QUERY_STATUS_CODE | WINHTTP_QUERY_FLAG_NUMBER,
                                nullptr, &status, &size, nullptr)
        || status != HTTP_STATUS_OK) { throw unavailable; }
}

BOOL CALLBACK bringToFront(HWND window, LPARAM pid) {
    DWORD owner = 0;
    GetWindowThreadProcessId(window, &owner);
    if (owner == static_cast<DWORD>(pid) && IsWindowVisible(window) && !GetWindow(window, GW_OWNER)) {
        if (IsIconic(window)) { ShowWindowAsync(window, SW_RESTORE); }
        SetForegroundWindow(GetLastActivePopup(window));
        return FALSE;
    }
    return TRUE;
}

Code run(bool stopping, bool serverOnly, bool quiet) {
    wchar_t path[32768]{};
    const auto length = GetModuleFileNameW(nullptr, path, ARRAYSIZE(path));
    if (!length || length >= ARRAYSIZE(path)) { throw startup; }
    const auto root = fs::canonical(path).parent_path().parent_path();
    const auto serverExe = root / L"server/LibraryServer.exe";
    const auto clientExe = root / L"client/LibraryClient.exe";
    const auto file = root / L"config/server.json";
    const auto key = installationKey(root);
    Handle guard(CreateMutexW(nullptr, FALSE, (key + L".guard").c_str()));
    if (!guard) { throw busy; }
    const auto waitResult = WaitForSingleObject(guard.get(), 5000);
    if (waitResult != WAIT_OBJECT_0 && waitResult != WAIT_ABANDONED) { throw busy; }
    struct Unlock { HANDLE mutex; ~Unlock() { ReleaseMutex(mutex); } } unlock{guard.get()};

    auto server = existing(key + L".server", serverExe, stopping);
    auto client = existing(key + L".client", clientExe, false);
    if (stopping) {
        if (client.process) { throw closeClient; }
        if (server.process) { stop(server.process.get()); }
        return success;
    }
    const auto config = checkedConfig(file);
    const auto settings = settingsKey(config);
    verifyDriver();
    if (server.process && server.settings != settings) { throw changed; }
    if (client.process && (!server.process || client.settings != settings)) { throw closeClient; }
    if (!serverOnly) {
        for (const auto* relative : {L"LibraryClient.exe", L"Qt6Core.dll", L"Qt6Gui.dll", L"Qt6Widgets.dll",
                                     L"Qt6Network.dll", L"Qt6Svg.dll", L"platforms/qwindows.dll",
                                     L"imageformats/qsvg.dll", L"iconengines/qsvgicon.dll", L"qt.conf"}) {
            if (!fs::is_regular_file(clientExe.parent_path() / relative)) { throw incomplete; }
        }
    }
    // Limit child DLL search to the deployed application and Windows itself.
    wchar_t windows[32768]{};
    const auto count = GetWindowsDirectoryW(windows, ARRAYSIZE(windows));
    if (!count || count >= ARRAYSIZE(windows)) { throw startup; }
    const auto runtimePath = std::wstring(windows) + L"\\System32;" + windows;
    if (!SetEnvironmentVariableW(L"PATH", runtimePath.c_str())) { throw startup; }
    SetEnvironmentVariableW(L"QT_PLUGIN_PATH", nullptr);
    SetEnvironmentVariableW(L"QT_QPA_PLATFORM_PLUGIN_PATH", nullptr);
    const bool startServer = !server.process;
    if (startServer) {
        listening(config.port, 0);
        if (!fs::is_regular_file(root / L"server/libsodium.dll")) { throw incomplete; }
        server = launch(key + L".server", serverExe, L"--require-schema --config \"" + file.native() + L"\"", settings);
    }
    try {
        // Startup now includes one ODBC connection and one read-only statement before listen().
        const auto deadline = GetTickCount64() + 6000 + 2000ULL * config.database.timeoutSeconds;
        while (!listening(config.port, server.pid)) {
            if (GetTickCount64() >= deadline) { throw startup; }
            if (WaitForSingleObject(server.process.get(), 75) != WAIT_TIMEOUT) {
                DWORD code = 0;
                if (GetExitCodeProcess(server.process.get(), &code) && code == 3) { throw unavailable; }
                throw startup;
            }
        }
        checkHealth(config.port, config.database.timeoutSeconds);
        if (settingsKey(checkedConfig(file)) != settings) { throw changed; }
        if (WaitForSingleObject(server.process.get(), 0) != WAIT_TIMEOUT || !listening(config.port, server.pid)) {
            throw startup;
        }
        if (!serverOnly) {
            if (client.process) {
                if (!quiet) { EnumWindows(bringToFront, client.pid); }
            } else {
                client = launch(key + L".client", clientExe, L"--port " + std::to_wstring(config.port), settings);
                if (WaitForSingleObject(client.process.get(), 400) != WAIT_TIMEOUT) { throw incomplete; }
            }
        }
    } catch (...) {
        if (startServer) { stop(server.process.get()); }
        throw;
    }
    return success;
}
}  // namespace

int wmain(int argc, wchar_t* argv[]) {
    SetErrorMode(SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX | SEM_NOOPENFILEERRORBOX);
    bool quiet = false, serverOnly = false, stopping = false, invalid = false;
    for (int i = 1; i < argc; ++i) {
        const std::wstring_view option(argv[i]);
        if (option == L"--quiet") { quiet = true; }
        else if (option == L"--server-only") { serverOnly = true; }
        else if (option == L"--stop") { stopping = true; }
        else { invalid = true; }
    }
    Code result = arguments;
    try {
        if (!invalid && !(stopping && serverOnly)) { result = run(stopping, serverOnly, quiet); }
    } catch (Code error) { result = error; }
    catch (...) { result = startup; }
    if (quiet) {
        std::cout << "LibraryLauncher result=" << result << '\n';
    } else if (result != success || stopping) {
        MessageBoxW(nullptr, message(result), L"图书管理系统",
                    MB_OK | (result == success ? MB_ICONINFORMATION : MB_ICONWARNING));
    }
    return result;
}
