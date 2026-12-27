"""Copy only the HTTP tests and test-only clocks to an ignored folder, relocating literal fixture names."""
import ctypes
import hashlib
import json
import re
import secrets
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODULES = ("Auth", "Books", "Readers", "Loans", "BusinessE2E")
PREFIX = "LibrarySystem_Test_R2B_Regression_R5"
NAMES = {module: PREFIX + module for module in (*MODULES, "Gui")}
FILES = (
    "auth_integration.py", "http_cases.py", "business_support.py", "review_cases.py",
    "books/http_cases.py", "readers/http_cases.py", "loans/http_cases.py", "loans/concurrency.py",
    "loans/loan_fixture.py", "e2e/http_cases.py", "e2e/observations.py", "e2e/session_clock.py",
    "auth_clock_server.cpp", "loans/loan_clock_server.cpp",
)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def materialize(project, stage, gui=False):
    stage.mkdir(parents=True, exist_ok=False)
    names = {"LibrarySystem_Test_Integration": NAMES["Auth"]}
    names.update({"LibrarySystem_Test_" + mod: NAMES[mod] for mod in MODULES[1:]})
    names['"LibrarySystem_Test_" +'] = '"' + PREFIX + '" +'
    files = FILES
    if gui:
        files = ("auth_integration.py", "business_support.py", "gui_cases.py", "business_gui.py", "integration/qt_relay.py")
        # The GUI exercises the BusinessE2E module with a dedicated new database of its own.
        names = {"LibrarySystem_Test_BusinessE2E": NAMES["Gui"]}
        for selector in ("args.module", "self.args.module"):
            names['"LibrarySystem_Test_" + ' + selector] = (
                '{"BusinessE2E": "' + NAMES["Gui"] + '"}[' + selector + ']')
    report = {}
    for name in files:
        source = project / "tests" / name
        target = stage / "tests" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        original = source.read_bytes()
        content = original
        for old, new in names.items():
            content = content.replace(old.encode(), new.encode())
        # Check that reversing only the literal database relocation restores the original bytes.
        reverted = content
        for old, new in reversed(list(names.items())):
            reverted = reverted.replace(new.encode(), old.encode())
        if reverted != original:
            raise ValueError("Unexpected locator substitution in " + name)
        target.write_bytes(content)
        report[name] = {"source": sha(source), "staged": sha(target)}
    spec = "docs/04_interfaces/openapi.yaml"
    (stage / spec).parent.mkdir(parents=True)
    (stage / spec).write_bytes((project / spec).read_bytes())
    (stage / "config").mkdir()
    config = json.loads((project / "config/integration.example.json").read_text(encoding="utf8"))
    if config["database"]["name"] != "LibrarySystem_Test_Integration" or config["database"]["server"] != r".\SQLEXPRESS":
        raise ValueError("Unexpected integration configuration")
    config["database"]["name"] = NAMES["Auth"]
    (stage / "config/integration.example.json").write_text(json.dumps(config), encoding="utf8")
    return report


def compile_clocks(project, rc, stage):
    cache = dict(re.findall(r"^([A-Z_]+):[A-Z]+=(.+)$", (rc / "CMakeCache.txt").read_text(encoding="utf8"), re.M))
    if Path(cache["CMAKE_HOME_DIRECTORY"]).resolve() != project or cache["CMAKE_GENERATOR_PLATFORM"] != "x64":
        raise ValueError("Use an x64 build from this exact project.")
    build = stage / "clock_build"
    cmake = cache["CMAKE_COMMAND"]
    subprocess.run([cmake, "-S", HERE, "-B", build, "-G", cache["CMAKE_GENERATOR"], "-A", "x64",
                    "-DSOURCE=" + project.as_posix(), "-DRC=" + rc.as_posix(), "-DSTAGE=" + stage.as_posix(),
                    "-DDEPS=" + cache["LIBRARY_DEPS_DIR"]], check=True)
    subprocess.run([cmake, "--build", build, "--config", "Release", "--parallel", "2"], check=True)


def credentials(binary, module, project, run):
    dll = binary / "libsodium.dll"
    if sha(dll) != "5e861c04254bb60aa8d99cee03348bf35d7b8d184cb9417bd88b6dc746e21b1e":
        raise ValueError("Expected the pinned x64 1.0.23 DLL")
    sodium = ctypes.CDLL(str(dll))
    if sodium.sodium_init() < 0:
        raise RuntimeError("libsodium failed")
    encode = sodium.crypto_pwhash_str_alg
    encode.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint64, ctypes.c_uint64, ctypes.c_size_t, ctypes.c_int]
    verify = sodium.crypto_pwhash_str_verify
    verify.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint64]
    values, digests = {}, []
    for name in ("demo.admin", "0001", "读者乙"):
        value = secrets.token_urlsafe(24)
        if name == "读者乙":
            value = "  书!" + value + "  "
        values[name] = value
        raw = value.encode()
        buf = ctypes.create_string_buffer(sodium.crypto_pwhash_strbytes())
        if encode(buf, raw, len(raw), sodium.crypto_pwhash_opslimit_moderate(),
                  sodium.crypto_pwhash_memlimit_moderate(), sodium.crypto_pwhash_alg_argon2id13()) or \
                verify(buf, raw, len(raw)):
            raise RuntimeError("Argon2id profile unavailable")
        digests.append(buf.value.decode("ascii"))
        ctypes.memset(buf, 0, len(buf))
    result = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                             "-File", HERE / "prepare.ps1", "-Project", project, "-Module", module],
                            input=json.dumps({"run": run, "hashes": digests}).encode(), capture_output=True, timeout=90)
    if result.returncode:
        safe = re.findall(rb"SQL Server error [\d /,line]+", result.stderr)
        raise RuntimeError("New database setup refused: " + module + " " + str(safe))
    return values
