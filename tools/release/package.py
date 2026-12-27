"""Build or recheck a clean course candidate. Standard Python 3.10+, no private material."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED, ZipInfo

ROOT = Path(__file__).resolve().parents[2]
NAME = "LibrarySystem_R5_Candidate"
DESIGN, DB, APP = "01_设计文档", "02_数据库备份", "03_程序"
PROGRAM, SRC = APP + "/可运行程序", APP + "/项目源代码"
BAK = DB + "/LibrarySystem.bak"
SUMS = "SHA256SUMS.txt"
TITLE = "图书管理系统设计及开发"
SQL = ("restore.ps1", "common.ps1", "media.ps1", "schema.sql", "verify.sql")
CACHE = {"build", ".git", ".vs", ".vscode", "__pycache__", "secrets", "CMakeFiles", ".codex"}
EXCLUDE = {".user", ".key", ".dpapi", ".secret", ".pdb", ".ilk", ".obj", ".pptx",
           ".log", ".lib", ".ldf", ".mdf", ".ndf", ".pyc", ".vcxproj", ".suo", ".tmp"}
SOURCE = {"CMakeLists.txt", "CMakePresets.json", "config/server.example.json", "config/release.example.json",
          "tools/prepare_qt.ps1", "database/scripts/01_schema.sql", "database/scripts/06_course.sql"}
TOOLING = ("tools/distribution/", "tools/release_database/")
SKIP = {"test_program.py", "check_guards.ps1", "smoke.ps1"}
PROJECT = ("src/", "cmake/", "include/")
RUNTIME = {
    "启动程序.bat", "停止服务.bat", "第三方软件许可.txt", "config/server.json", "scripts/LibraryLauncher.exe",
    "server/LibraryServer.exe", "server/libsodium.dll", "client/LibraryClient.exe", "client/qt.conf",
    "client/iconengines/qsvgicon.dll", "client/imageformats/qsvg.dll", "client/platforms/qwindows.dll",
    "licenses/Qt-Notices.txt", "licenses/libsodium-1.0.23.LICENSE", "licenses/httplib.LICENSE",
    "licenses/json.LICENSE", "licenses/GPL-3.0-only.txt", "licenses/LGPL-3.0-only.txt",
    "licenses/qt-source/qtbase-everywhere-src-6.12.1.tar.xz",
    "licenses/qt-source/qtsvg-everywhere-src-6.12.1.tar.xz",
    "client/msvcp140_1.dll", "client/msvcp140_2.dll",
    *("client/Qt6" + item + ".dll" for item in ("Core", "Gui", "Network", "Svg", "Widgets")),
    *(part + "/" + lib + ".dll" for part in ("client", "server")
      for lib in ("msvcp140", "vcruntime140", "vcruntime140_1")),
}


def require(ok, why):
    if not ok:
        raise ValueError(why)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def files(folder):
    names = set()
    for entry in folder.rglob("*"):
        require(not entry.is_symlink(), "Unexpected link")
        if entry.is_file():
            names.add(entry.relative_to(folder).as_posix())
    return names


def is_source(name):
    p = PurePosixPath(name)
    return (name in SOURCE or (name.startswith(PROJECT) and p.name != ".gitkeep")
            or (name.startswith(TOOLING) and p.name not in SKIP)
            or (p.parent.as_posix() in {"tests", "tests/books", "tests/readers", "tests/loans"}
                and (p.name == "CMakeLists.txt" or p.suffix in (".cpp", ".hpp"))))


def source(snapshot):
    """Read only indexed sources at the frozen commit. Never copy the developer's work tree."""
    rev = subprocess.check_output(["git", "rev-parse", "--verify", snapshot + "^{commit}"], cwd=ROOT,
                                  text=True).strip()
    paths = ["CMakeLists.txt", "CMakePresets.json", "cmake", "config", "include", "src", "database/scripts",
             "tests", "tools/prepare_qt.ps1", "tools/distribution", "tools/release_database", "tools/release"]
    gz = subprocess.check_output(["git", "archive", "--format=zip", rev, "--", *paths], cwd=ROOT)
    result = {}
    with ZipFile(io.BytesIO(gz)) as tree:
        for entry in tree.namelist():
            if not entry.endswith("/") and is_source(entry):
                result[SRC + "/" + entry] = tree.read(entry)
        for name in SQL:
            result[DB + "/" + name] = tree.read("tools/release_database/" + name)
        result[DB + "/restore_course.ps1"] = tree.read("tools/release/restore_course.ps1")
        for dst, name in (("请先阅读.txt", "read_first.txt"), (SRC + "/源代码构建说明.txt", "build_notes.txt")):
            text = tree.read("tools/release/" + name).decode("utf-8-sig")
            result[dst] = ("\r\n".join(text.splitlines()) + "\r\n").encode("utf-8-sig")
    print("Frozen source", rev, "files", sum(n.startswith(SRC + "/") for n in result))
    return result


def expected(args):
    content = source(args.commit)
    audit_path = "docs/06_testing/evidence/r5/report/report_audit.json"
    verify = json.loads(subprocess.check_output(["git", "show", args.commit + ":" + audit_path], cwd=ROOT))
    for ext in ("pdf", "docx"):
        name = TITLE + "." + ext
        data = (args.report / name).read_bytes()
        require(digest(data) == verify[ext + "_sha256"], "Report differs from audited copy")
        content[DESIGN + "/" + name] = data
    for part, name in ((DB, "数据库恢复说明.pdf"), (APP, "程序使用说明.pdf")):
        data = (args.manuals / name).read_bytes()
        require(data.startswith(b"%PDF-"), "Invalid handbook")
        content[part + "/" + name] = data
    data = args.backup.read_bytes()
    require(args.backup.name == "LibrarySystem.bak" and len(data) == 5230592 and
            digest(data).upper().encode() in content[DB + "/restore_course.ps1"], "Backup mismatch")
    content[BAK] = data
    require(files(args.program) == RUNTIME, "Distribution differs from the 33-file allowlist")
    for name in RUNTIME:
        content[PROGRAM + "/" + name] = (args.program / name).read_bytes()
    package_config = json.loads(content[PROGRAM + "/config/server.json"])
    example = json.loads(content[SRC + "/config/release.example.json"])
    require(package_config == example and package_config["database"]["name"] == "LibrarySystem" and
            package_config["http"]["port"] == 18080, "Unexpected default connection")
    lines = [digest(b) + "  " + n + "\n" for n, b in sorted(content.items())]
    content[SUMS] = "".join(lines).encode("utf-8")
    return content


def check_entry(name, data):
    p = PurePosixPath(name)
    require(p.as_posix() == name and not p.is_absolute() and ".." not in p.parts
            and not CACHE.intersection(p.parts) and not re.search(r'[:\\\x00-\x1f]', name)
            and p.suffix.lower() not in EXCLUDE and (p.suffix.lower() != ".bak" or name == BAK)
            and data, "Forbidden package path or empty file: " + name)
    home = str(Path.home())
    for value in (home, home.replace("\\", "/"), home.replace("\\", "\\\\"), ".codex\\", ".codex/"):
        for encoding in ("utf-8", "utf-16-le"):
            require(value.encode(encoding) not in data, "Personal path in " + name)
    if p.suffix == ".docx":
        with ZipFile(io.BytesIO(data)) as doc:
            for part in doc.namelist():
                if part.endswith((".xml", ".rels")):
                    check_entry(part, doc.read(part))
    if p.suffix not in (".dll", ".bak", ".xz"):
        require(not re.search(rb"(?i)bearer\s+[a-z0-9_-]{40,}|-----BEGIN\s+[\w ]*PRIVATE\s+KEY-----|"
                              rb"\$argon2id\$v=\d+\$m=[0-9]+,t=\d+,p=\d+\$[a-zA-Z0-9+/]{15,}\$", data),
                "Review sensitive material in " + name)


def named_archive(args):
    if not args.member_file:
        return None
    require(args.member_file.is_file() and args.member_file.name.endswith(".local.json"),
            "Select the local, untracked course profile")
    fields = json.loads(args.member_file.read_text(encoding="utf-8-sig"))
    components = [fields["class_name"], fields["student_id"], fields["name"], "组"]
    require(all(isinstance(s, str) and re.fullmatch(r"[A-Za-z0-9\u3400-\u9fff ·.（）()\-]{1,42}", s)
                and s == s.strip(" .") for s in components) and fields["student_id"].isdigit(),
            "Invalid class, student number or member name")
    return args.dest / ("_".join(components) + ".zip")


def build(args, content):
    named = named_archive(args)
    require(named is None or not named.exists(), "An archive already exists under the course name")
    folder = args.dest / NAME
    archive = folder.with_suffix(".zip")
    require(not folder.exists() and not archive.exists(), "Choose an unused output location")
    folder.mkdir(parents=True)
    with ZipFile(archive, "x") as z:
        for name, data in sorted(content.items()):
            file = folder / name
            file.parent.mkdir(parents=True, exist_ok=True)
            with file.open("xb") as out:
                out.write(data)
            info = ZipInfo(NAME + "/" + name, date_time=(2026, 12, 27, 0, 0, 0))
            info.external_attr = 0o100644 << 16
            z.writestr(info, data, compress_type=ZIP_STORED if name.endswith(".xz") else ZIP_DEFLATED,
                       compresslevel=6)
    if named:
        try:
            with named.open("xb") as out:
                out.write(archive.read_bytes())
        except OSError:
            raise ValueError("Cannot create the separate course archive") from None


def verify(args, content):
    folder = args.dest / NAME
    archive = folder.with_suffix(".zip")
    require(files(folder) == set(content), "Candidate directory mismatch")
    with ZipFile(archive) as z:
        names = [NAME + "/" + n for n in sorted(content)]
        require(z.namelist() == names and len(set(n.casefold() for n in names)) == len(names), "ZIP name mismatch")
        require(z.testzip() is None, "CRC mismatch")
        for name, data in content.items():
            require((folder / name).read_bytes() == data == z.read(NAME + "/" + name),
                    "Content mismatch in " + name)
        if args.extract:
            args.extract.mkdir(parents=True, exist_ok=False)
            z.extractall(args.extract)
            root = args.extract / NAME
            require(files(root) == set(content) and all((root / n).read_bytes() == b for n, b in content.items()),
                    "Extracted contents differ from the snapshot")
            print("PASS fresh extraction, every file compared byte-for-byte")
    named = named_archive(args)
    if named:
        require(named.is_file() and named.read_bytes() == archive.read_bytes(),
                "Course ZIP differs from the tested package")
        print("PASS matching single-member course filename and ZIP contents, private fields withheld")
    print("PASS allowlist, configuration, no developer profiles, DOCX XML, original report and backup hashes")
    print("PASS ZIP CRC, unique names, full contents and manifest", len(content), "files",
          sum(map(len, content.values())), "uncompressed bytes")
    print("ZIP", archive.stat().st_size, "bytes SHA256", digest(archive.read_bytes()))
    for key in sorted(content):
        if key.endswith((".exe", ".pdf", ".docx", ".bak")) or key == SUMS:
            print(key, len(content[key]), digest(content[key]))


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    for flag in ("dest", "backup", "program", "manuals", "report"):
        cli.add_argument("--" + flag, type=Path, required=True)
    cli.add_argument("--commit", required=True)
    cli.add_argument("--extract", type=Path)
    cli.add_argument("--member-file", type=Path, help="Optional private profile for the separate course ZIP")
    cli.add_argument("--verify-only", action="store_true")
    options = cli.parse_args()
    items = expected(options)
    for path, blob in items.items():
        check_entry(path, blob)
    if not options.verify_only:
        build(options, items)
    verify(options, items)
