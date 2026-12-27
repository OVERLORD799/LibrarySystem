"""Exercise service startup only. No GUI interaction, SQL writes, credentials or external network."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import ctypes
from ctypes import wintypes
import hashlib
from http.client import HTTPConnection
import json
import os
from pathlib import Path
import shutil
import socket
import struct
import subprocess
import threading
import time
import uuid
from zipfile import ZIP_DEFLATED, ZipFile


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def files(root: Path) -> dict[str, str]:
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in root.rglob("*") if p.is_file()}


def listeners(port: int) -> list[tuple[str, int]]:
    get_table = ctypes.WinDLL("iphlpapi").GetExtendedTcpTable
    size = wintypes.DWORD(0)
    for _ in range(5):
        buffer = ctypes.create_string_buffer(size.value)
        result = get_table(buffer, ctypes.byref(size), False, socket.AF_INET, 3, 0)
        if result == 122:  # ERROR_INSUFFICIENT_BUFFER
            continue
        require(result == 0, "Cannot read local IPv4 listener table")
        data = buffer.raw
        found = []
        for offset in range(4, 4 + 24 * struct.unpack_from("<I", data)[0], 24):
            if struct.unpack_from(">H", data, offset + 8)[0] == port:
                addr = socket.inet_ntoa(data[offset + 4:offset + 8])
                found.append((addr, struct.unpack_from("<I", data, offset + 20)[0]))
        return found
    raise RuntimeError("Unstable IPv4 listener table")


def ready(port: int, pid: int) -> None:
    require(listeners(port) == [("127.0.0.1", pid)], "Expected exactly the original loopback listener")
    connection = HTTPConnection("127.0.0.1", port, timeout=7)
    try:
        connection.request("GET", "/api/health")
        response = connection.getresponse()
        require(response.status == 200 and json.loads(response.read()) == {"database": "up", "status": "ok"},
                "Health failed")
    finally:
        connection.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("program", type=Path)
    parser.add_argument("--build", type=Path, help="Create a NEW program folder via PowerShell 5.1 defaults first")
    parser.add_argument("--database", default="LibrarySystem_Dev")
    parser.add_argument("--work", type=Path, help="New directory for the test archive and extracted copy")
    args = parser.parse_args()
    require(args.database == "LibrarySystem_Dev" or args.database.startswith("LibrarySystem_RestoreValidation_R5"),
            "Only Dev or an R5 restoration-validation database can be probed")
    if args.build:
        # DIST-01. -File in Windows PowerShell 5.1 evaluates parameter defaults
        # before $PSScriptRoot is available. Both optional paths must be omitted.
        require(not args.program.exists(), "Use a fresh program directory with --build")
        powershell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
        command = [powershell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                   Path(__file__).with_name("build_program.ps1"), "-BuildDirectory", args.build,
                   "-OutputDirectory", args.program]
        subprocess.run(command, check=True)
        captured = files(args.program)
        retry = subprocess.run(command, capture_output=True, timeout=30)
        require(retry.returncode != 0 and files(args.program) == captured, "Existing program folder changed")
        print("PASS DIST-01 Windows PowerShell -File default paths and rejection of an existing target")
    package = args.program.resolve(strict=True)
    workspace = (args.work or Path("build/distribution-tests") / uuid.uuid4().hex).resolve()
    require(not workspace.is_relative_to(package), "Test workspace must be outside the program")
    workspace.mkdir(parents=True, exist_ok=False)
    archive = workspace / "test-program.zip"
    installed = workspace / "解压 运行" / "图书管理系统"
    baseline = files(package)
    require(not any(name.endswith((".pdb", ".obj", ".ilk", ".bak", ".dpapi")) for name in baseline),
            "Unexpected file in deployment")
    with ZipFile(archive, "x", compression=ZIP_DEFLATED) as zip_file:
        for name in baseline:
            zip_file.write(package / name, name)
    with ZipFile(archive) as zip_file:
        require(zip_file.testzip() is None, "Damaged test archive")
        zip_file.extractall(installed)
    require(files(installed) == baseline, "Extracted files differ from package")
    print(f"PASS PKG-01  ZIP CRC and SHA-256 equality for {len(baseline)} files under Chinese + space path")

    system = os.environ["SystemRoot"]
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("QT", "QML", "CMAKE", "VS", "VC"))}
    env["PATH"] = f"{system}\\System32;{system}"
    options = dict(env=env, cwd=workspace, creationflags=subprocess.CREATE_NO_WINDOW)
    start = ["--server-only"]
    stop = ["--stop"]

    def invoke(flags: list[str], expected: int = 0, root: Path = installed) -> None:
        completed = subprocess.run([root / "scripts/LibraryLauncher.exe", "--quiet", *flags],
                                   capture_output=True, timeout=20, **options)
        require(completed.returncode == expected and completed.stdout.strip() == f"LibraryLauncher result={expected}".encode(),
                f"Launcher expected {expected}, got {completed.returncode}")

    config = installed / "config/server.json"
    initial = json.loads(config.read_text("utf-8-sig"))
    require(initial["database"]["name"] == "LibrarySystem" and initial["http"]["port"] == 18080,
            "Fresh release settings must point at LibrarySystem, port 18080")
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]

    def settings(*, db: str = args.database, instance: str = ".\\SQLEXPRESS", bind: int = port,
                 driver: str = "ODBC Driver 18 for SQL Server") -> None:
        initial["database"].update(name=db, server=instance, driver=driver, timeoutSeconds=2)
        initial["http"]["port"] = bind
        config.write_text(json.dumps(initial), encoding="utf-8-sig")

    held = config.with_suffix(".held")
    try:
        config.rename(held)
        invoke(start, 3)
        held.rename(config)
        config.write_text('{"http":', encoding="utf-8")
        invoke(start, 3)
        settings(bind=65536)
        invoke(start, 3)
        settings(driver="ODBC Driver 17 for SQL Server")
        invoke(start, 3)
        invoke(stop + start, 2)
        require(not listeners(port), "Rejected configuration left a listener")
        print("PASS PKG-02  Missing file, invalid JSON, integer range, wrong driver label and conflicting flags")

        settings()
        library = installed / "server/libsodium.dll"
        library.rename(library.with_suffix(".held"))
        invoke(start, 7)
        library.with_suffix(".held").rename(library)
        require(not listeners(port), "Missing dependency left a listener")
        print("PASS PKG-03  Missing libsodium fails before startup")

        with socket.socket() as foreign:
            foreign.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            foreign.bind(("127.0.0.1", port))
            foreign.listen()
            foreign.settimeout(0.25)
            invoke(start, 5)
            invoke(stop)
            require(listeners(port) == [("127.0.0.1", os.getpid())], "Unrelated listener affected")
            try:
                conn, _ = foreign.accept()
            except TimeoutError:
                pass
            else:
                conn.close()
                raise RuntimeError("Launcher contacted unrelated listener")
        print("PASS PKG-04  Occupied port rejected, unrelated socket neither contacted nor stopped")

        # QA-A04. A reachable SQL database is not necessarily an application installation.
        settings(db="master")
        invoke(start, 6)
        require(not listeners(port), "Unrelated schema accepted as a business database")
        probe_result = subprocess.run([installed / "server/LibraryServer.exe", "--config", config, "--probe"],
                                      capture_output=True, timeout=15, **options)
        require(probe_result.returncode == 0 and b"master" in probe_result.stdout,
                "Generic probe must remain available on a reachable database")
        print("PASS QA-A04  Accessible, incompatible DB rejected for deployment, standalone probe remains valid")
        settings(db="LibrarySystem_NotPresent_" + uuid.uuid4().hex)
        invoke(start, 6)
        require(not listeners(port), "Wrong database left a listener")
        settings(instance="lpc:.\\NoSuchInstance_" + uuid.uuid4().hex[:6])
        invoke(start, 6)
        require(not listeners(port), "Unreachable instance left a listener")
        print("PASS PKG-05  Invalid database and unavailable local SQL instance, failed startup rolled back")

        settings()
        service = installed / "server/LibraryServer.exe"
        direct = subprocess.Popen([service, "--config", config], stdin=subprocess.DEVNULL,
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **options)
        try:
            deadline = time.monotonic() + 6
            while not listeners(port) and direct.poll() is None and time.monotonic() < deadline:
                time.sleep(0.05)
            ready(port, direct.pid)
            invoke(start, 5)
            invoke(stop)
            require(direct.poll() is None, "A manually started server was terminated")
            ready(port, direct.pid)
        finally:
            if direct.poll() is None:
                direct.terminate()  # Only the exact child handle opened here.
            direct.wait(timeout=5)
        print("PASS PKG-06  Manually launched same-path server preserved and still healthy")

        gate = threading.Barrier(2)

        def simultaneous_start() -> None:
            gate.wait(timeout=5)
            invoke(start)

        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(simultaneous_start) for _ in range(2)]
            for future in futures:
                future.result()
        rows = listeners(port)
        require(len(rows) == 1, "Concurrent startup produced duplicate listeners")
        pid = rows[0][1]
        ready(port, pid)
        invoke(start)
        ready(port, pid)
        print("PASS PKG-07  Simultaneous and repeated launch reuse one healthy PID, Windows-only PATH")

        second = workspace / "第二套安装 副本"
        for item in ("scripts", "server", "config"):
            shutil.copytree(installed / item, second / item)
        invoke(start, 5, second)
        invoke(stop, root=second)
        ready(port, pid)
        print("PASS PKG-08  A second installation cannot stop or claim the first")

        settings(db="LibrarySystem_NotPresent_" + uuid.uuid4().hex)
        invoke(start, 8)
        ready(port, pid)
        config.rename(held)
        invoke(stop)
        require(not listeners(port), "Service survived explicit owned stop")
        invoke(stop)
        held.rename(config)
        print("PASS PKG-09  Changed configuration requires restart, missing config permits stop, second stop is safe")

        settings()
        invoke(start)
        ready(port, listeners(port)[0][1])
        invoke(stop)
        require(not listeners(port), "Port not released after recovery")
        require(files(package) == baseline, "Original package changed")
        print("PASS PKG-10  Recovery, loopback health, shutdown and unchanged original deployment")
    finally:
        invoke(stop)


if __name__ == "__main__":
    main()
