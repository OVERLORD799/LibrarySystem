#include "infra/local_input.hpp"
#include <windows.h>
#include <array>
#include <cstdio>

namespace library {
namespace {
template<class T, std::size_t Size>
struct Buffer {
    std::array<T, Size> value{};
    ~Buffer() { SecureZeroMemory(value.data(), sizeof(value)); }
};
}  // namespace

bool readLocalPassword(std::string& target) {
    const auto handle = GetStdHandle(STD_INPUT_HANDLE);
    DWORD mode{};
    if (GetConsoleMode(handle, &mode)) {
        Buffer<wchar_t, 4096> input;
        DWORD chars{};
        std::fputs("Enter the initial password (hidden): ", stderr);
        if (!SetConsoleMode(handle, (mode | ENABLE_LINE_INPUT) & ~ENABLE_ECHO_INPUT)) { return false; }
        const auto ok = ReadConsoleW(handle, input.value.data(), 4096, &chars, nullptr);
        const auto restored = SetConsoleMode(handle, mode);
        std::fputc('\n', stderr);
        if (!ok || !restored || !chars || input.value[chars - 1] != L'\n') { return false; }
        --chars;
        if (chars && input.value[chars - 1] == L'\r') { --chars; }
        const int size = WideCharToMultiByte(CP_UTF8, WC_ERR_INVALID_CHARS, input.value.data(),
                                             chars, nullptr, 0, nullptr, nullptr);
        if (size <= 0) { return false; }
        target.resize(size);
        return WideCharToMultiByte(CP_UTF8, WC_ERR_INVALID_CHARS, input.value.data(),
                                   chars, target.data(), size, nullptr, nullptr) == size;
    }
    if (GetFileType(handle) != FILE_TYPE_PIPE) { return false; }
    // 约定父进程写入一段无 BOM、无额外换行的 UTF-8，关闭管道表示结束。
    Buffer<char, 4096> input;
    for (;;) {
        DWORD n{};
        if (!ReadFile(handle, input.value.data(), 4096, &n, nullptr)) {
            if (GetLastError() != ERROR_BROKEN_PIPE) { return false; }
            break;
        }
        if (!n) { break; }
        if (target.size() + n > 4096) { return false; }
        target.append(input.value.data(), n);
    }
    return !target.empty() && MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, target.data(),
                                                  static_cast<int>(target.size()), nullptr, 0) > 0;
}
}  // namespace library
