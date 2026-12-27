"""Stage the allowlisted x64 Release files. Build machine only, standard library."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import posixpath
import re
import shutil
import struct
import subprocess
import sys
import tarfile
import tempfile
import uuid

HERE = Path(__file__).resolve().parent
VERSION = "6.12.1"
QT_FILES = ("Qt6Core.dll", "Qt6Gui.dll", "Qt6Network.dll", "Qt6Widgets.dll", "Qt6Svg.dll",
            "platforms/qwindows.dll", "iconengines/qsvgicon.dll", "imageformats/qsvg.dll")
QT_URL = f"https://download.qt.io/official_releases/qt/6.12/{VERSION}/submodules/"
SOURCES = {
    "qtbase": "cd837bb9fd631e20439a04eaa0c2f252f19ad92fdf5adf10229d0fbc2fab2d53",
    "qtsvg": "6a7157a9a0556a129ae6582c7fbe57a0d6c0b83083cfcbd38d5d4a93b30c46e1",
}
LICENSES = {
    "httplib.LICENSE": ("https://raw.githubusercontent.com/yhirose/cpp-httplib/v0.72.0/LICENSE",
                        "4b45cbe16d7b71b89ae6127e26e0d90a029198ca5e958ad8e3d0b8bbed364d8b"),
    "json.LICENSE": ("https://raw.githubusercontent.com/nlohmann/json/v3.12.0/LICENSE.MIT",
                     "46a65cffd1ea955132d95a8dd921640714a8d6b537d2e4e482d31145ae95b603"),
}
QT_TARGETS = {"Core", "Gui", "Widgets", "Network", "QWindowsIntegrationPlugin", "Svg",
              "QSvgIconPlugin", "QSvgPlugin", "EntryPointPrivate", "BundledHarfbuzz",
              "BundledPcre2", "BundledZLIB", "BundledLibpng", "BundledFreetype"}
CRT = re.compile(r"(?:concrt|msvcp|vcruntime|vccorlib)140(?:_\w+)?\.dll", re.I)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify(path: Path, expected: str) -> None:
    if sha256(path) != expected:
        raise ValueError(f"Checksum mismatch: {path.name}")


def fetch(cache: Path, filename: str, url: str, expected: str) -> Path:
    path = cache / filename
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        download = path.with_name(f"{filename}.{uuid.uuid4().hex}.part")
        subprocess.run(["curl.exe", "--proto", "=https", "--proto-redir", "=https",
                        "--fail", "--location", "--retry", "2", "--max-time", "600",
                        "--output", download, url], check=True)
        verify(download, expected)
        download.rename(path)  # Windows refuses to replace a concurrent download.
    verify(path, expected)
    return path


def copy(source: Path, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    with source.open("rb") as original, target.open("xb") as result:
        shutil.copyfileobj(original, result)


def notices(qt: Path, source_cache: Path, licenses: Path) -> None:
    for name, (url, expected) in LICENSES.items():
        copy(fetch(source_cache, name, url, expected), licenses / name)
    # Read copyright and license references from this SDK's SPDX records, not a
    # generic Qt dependency list. Full unmodified sources contain all notices.
    entries = []
    seen_targets = set()
    for module, expected in SOURCES.items():
        stem = f"{module}-everywhere-src-{VERSION}"
        filename = f"{stem}.tar.xz"
        source = fetch(source_cache, filename, QT_URL + filename, expected)
        copy(source, licenses / "qt-source" / filename)
        verify(licenses / "qt-source" / filename, expected)
        sbom = json.loads((qt / f"sbom/{module}-{VERSION}.spdx.json").read_text("utf-8"))
        license_files = set()
        for item in sbom["packages"]:
            target = item["name"].split("_Attribution_")[0]
            if target not in QT_TARGETS:
                continue
            seen_targets.add(target)
            header = f"{item['name']} — {item['licenseConcluded']}\n{item['copyrightText']}"
            comment = item.get("comment", "")
            attribution = re.search(r"/src_dir/\w+/(.+/qt_attribution\.json)", comment)
            specific = re.search(r"License file: (.+)", comment)
            if specific:
                if not attribution:
                    raise ValueError(f"No source for {item['name']}")
                relative = posixpath.normpath(str(PurePosixPath(attribution[1]).parent / specific[1]))
                license_files.add(relative)
                header += f"\n{stem}/{relative}"
            entries.append(header)
        # Keep release-only notice files in one plain-text document, never
        # extract arbitrary archive paths into the destination.
        with tarfile.open(source, "r|xz") as contents:
            for member in contents:
                relative = member.name.removeprefix(stem + "/")
                if not member.isfile() or member.name == relative:
                    continue
                standard = module == "qtbase" and relative.startswith("LICENSES/") and not (
                    "Commercial" in relative or "GFDL" in relative)
                if not standard and relative not in license_files:
                    continue
                raw = contents.extractfile(member).read()
                if relative in ("LICENSES/LGPL-3.0-only.txt", "LICENSES/GPL-3.0-only.txt"):
                    (licenses / PurePosixPath(relative).name).write_bytes(raw)
                else:
                    entries.append(f"{member.name}\n\n{raw.decode('utf-8-sig')}")
                license_files.discard(relative)
        if license_files:
            raise ValueError(f"Unresolved Qt license files: {sorted(license_files)}")
    if QT_TARGETS - seen_targets:
        raise ValueError("Incomplete Qt SBOM")
    for name in ("LGPL-3.0-only.txt", "GPL-3.0-only.txt"):
        if not (licenses / name).is_file():
            raise ValueError(f"Missing Qt license {name}")
    (licenses / "Qt-Notices.txt").write_text("\n\n--------------------\n\n".join(entries), "utf-8")


def deploy_qt(qt: Path, stage: Path, client: Path) -> None:
    work = Path(tempfile.mkdtemp(prefix="qt-", dir=stage))
    copy(client / "LibraryClient.exe", work / "LibraryClient.exe")
    subprocess.run([qt / "bin/windeployqt.exe", "--release", "--no-patchqt", "--no-compiler-runtime",
                    "--no-translations", "--no-system-d3d-compiler", "--no-system-dxc-compiler",
                    "--no-opengl-sw", "--no-quick-import", "--include-plugins", "qsvg,qsvgicon",
                    work / "LibraryClient.exe"], check=True)
    for relative in QT_FILES:
        origin = qt / ("plugins" if "/" in relative else "bin") / relative
        verify(work / relative, sha256(origin))
        copy(work / relative, client / relative)
    (client / "qt.conf").write_text("[Paths]\nPrefix=.\nPlugins=.\n", "ascii")


def latest(parent: Path) -> Path:
    versions = [p for p in parent.iterdir() if p.is_dir() and re.fullmatch(r"\d+(\.\d+)+", p.name)]
    return max(versions, key=lambda p: tuple(int(v) for v in p.name.split(".")))


def dependencies(visual_studio: Path, package: Path) -> None:
    # Resolve the actual import closure of every EXE and plug-in. Never use
    # developer PATH, DLLs from System32 as redistributables or the debug CRT.
    msvc = latest(visual_studio / "VC/Tools/MSVC")
    redist = latest(visual_studio / "VC/Redist/MSVC")
    dumpbin = msvc / "bin/Hostx64/x64/dumpbin.exe"
    runtime = redist / "x64/Microsoft.VC145.CRT"
    system = Path(os.environ["SystemRoot"]) / "System32"
    for folder in ("client", "server", "scripts"):
        base = package / folder
        pending = [p for p in base.rglob("*") if p.suffix.lower() in (".exe", ".dll")]
        while pending:
            image = pending.pop()
            binary = image.read_bytes()
            machine = struct.unpack_from("<H", binary, struct.unpack_from("<I", binary, 60)[0] + 4)[0]
            if machine != 0x8664:
                raise ValueError(f"Not x64: {image.name}")
            if image.suffix == ".exe" and (b".pdb" in binary.lower() or b":\\users\\" in binary.lower()):
                raise ValueError(f"Project EXE contains private path or debug information: {image.name}")
            output = subprocess.check_output([dumpbin, "/NOLOGO", "/DEPENDENTS", image])
            imports = re.findall(rb"^\s*([a-zA-Z0-9_.-]+\.dll)\s*$", output, re.I | re.M)
            if not imports:
                raise ValueError(f"Cannot parse imports: {image.name}")
            for name in sorted(set(i.decode("ascii").lower() for i in imports)):
                local = base / name
                if local.exists() or name.startswith(("api-ms-win-", "ext-ms-win-")):
                    continue
                if CRT.fullmatch(name):
                    copy(runtime / name, local)
                    pending.append(local)
                elif name.startswith(("qt6", "msvcp", "vcruntime", "libsodium")) or not (system / name).is_file():
                    raise ValueError(f"Missing release dependency: {image.name} -> {name}")
            print(f"{image.name} ({len(imports)} import entries) OK")
    print(f"MSVC x64 release CRT {redist.name}")


def main(build: Path, target: Path, deps: Path, source_cache: Path, vs: Path) -> None:
    if os.name != "nt" or sys.maxsize < 2**32:
        raise ValueError("Use x64 Windows and Python")
    binaries = build / "bin/Release"
    helper = build / "distribution"
    qt = deps / f"qt-{VERSION}"
    verify(binaries / "libsodium.dll", "5e861c04254bb60aa8d99cee03348bf35d7b8d184cb9417bd88b6dc746e21b1e")
    verify(binaries / "libsodium-1.0.23.LICENSE", "508a76d186356c0dd807a670ef510964f8724557024796a2c426c6c0e19ab683")
    target.mkdir(parents=True, exist_ok=False)
    copy(binaries / "LibraryClient.exe", target / "client/LibraryClient.exe")
    for item in ("LibraryServer.exe", "libsodium.dll"):
        copy(binaries / item, target / "server" / item)
    copy(helper / "Release/LibraryLauncher.exe", target / "scripts/LibraryLauncher.exe")
    copy(HERE.parent.parent / "config/release.example.json", target / "config/server.json")
    copy(binaries / "libsodium-1.0.23.LICENSE", target / "licenses/libsodium-1.0.23.LICENSE")
    copy(HERE / "third_party.txt", target / "第三方软件许可.txt")
    for title, option in (("启动程序", ""), ("停止服务", " --stop")):
        command = f'@echo off\r\nsetlocal DisableDelayedExpansion\r\n"%~dp0scripts\\LibraryLauncher.exe"{option}\r\nexit /b %errorlevel%\r\n'
        (target / f"{title}.bat").write_bytes(command.encode("ascii"))
    deploy_qt(qt, helper, target / "client")
    dependencies(vs, target)
    notices(qt, source_cache, target / "licenses")
    files = sorted(f for f in target.rglob("*") if f.is_file())
    print(f"Program assembled: {len(files)} files, {sum(f.stat().st_size for f in files)} bytes.")


if __name__ == "__main__":
    main(*(Path(argument).resolve() for argument in sys.argv[1:]))
