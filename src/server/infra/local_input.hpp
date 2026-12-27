#pragma once
#include <string>

namespace library {
// Windows 非回显控制台，或父进程的匿名管道。明文不经过命令行和配置文件。
bool readLocalPassword(std::string& target);
}  // namespace library
