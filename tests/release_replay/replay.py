"""Replay the existing HTTP assertions against five fresh local databases. Single use, no credential files."""
import argparse
import collections
import io
import json
import re
import runpy
import subprocess
import sys
import traceback
import uuid
from pathlib import Path
from types import SimpleNamespace

from fixtures import HERE, MODULES, NAMES, compile_clocks, credentials, materialize, sha

ROOT = HERE.parents[1]


def fresh():
    checks = " OR ".join(f"DB_ID(N'{name}') IS NOT NULL" for name in NAMES.values())
    result = subprocess.run(["sqlcmd", "-S", r".\SQLEXPRESS", "-E", "-C", "-b", "-d", "master", "-Q",
                             f"IF {checks} THROW 51722,'At least one replay database already exists.',1;"],
                            capture_output=True, timeout=15)
    if result.returncode:
        raise SystemExit("Cannot confirm five unused names. No replay attempted.")


def rollup(events):
    counts = collections.Counter(tuple(event) for event in events)
    return [list(event) + [n] for event, n in sorted(counts.items())]


def main():
    if not __debug__:
        raise SystemExit("Assertions required")
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", type=Path, default=ROOT, help="Read-only source tree of the Release build")
    parser.add_argument("--build", default="build/r5/rc")
    parser.add_argument("--create", action="store_true", required=True, help="Create the five exact reserved databases")
    args = parser.parse_args()
    fresh()
    project = args.project.resolve()
    rc = (project / args.build).resolve()
    binary = rc / "bin/Release"
    server_hash = sha(binary / "LibraryServer.exe")
    nonce = uuid.uuid4().hex
    stage = ROOT / ("build/r5/http_" + uuid.uuid4().hex[:10])
    sources = materialize(project, stage)
    compile_clocks(project, rc, stage)
    summary = {"serverSha256": server_hash, "sources": sources, "suites": {}}
    print("Evidence workspace:", stage.relative_to(ROOT).as_posix(), flush=True)
    sys.path[:0] = [str(stage / "tests"), str(project / "build/verification/openapi_tool")]
    import auth_integration as auth
    import business_support as business
    guard = f"""IF NOT EXISTS (SELECT 1 FROM sys.extended_properties WHERE class=0
              AND name=N'LibrarySystemReplay' AND CONVERT(nvarchar(32),value)=N'{nonce}')
              THROW 51723,'Wrong replay identity.',1;\n"""

    class AuthReplay(auth.Run):
        def initialize(self):
            # The actual product refuses activation on regression copies. Do not count that independent IT-03 test.
            self.log("NOT RUN local account activation/replay. Synthetic isolated identities already provisioned.")

        def sql(self, statement, *, write=False):
            return super().sql(guard + statement, write=write)

    class BusinessReplay(business.BusinessRun):
        @property
        def guard(self):
            return super().guard + "\n" + guard

        def log(self, text):
            # The extra-long isolated DB name looks like a bearer credential to the original leak detector.
            # Keep that detector unchanged and compact only this exact database identifier in logs.
            super().log(text.replace(self.db, "R5" + self.args.module))

    def run_suite(module, suite, inputs):
        options = SimpleNamespace(module=module, suite=suite, configuration="Release", build="build", gui_build=None)
        runner = AuthReplay if module == "Auth" else BusinessReplay
        original = sys.stdin
        try:
            sys.stdin = io.StringIO(json.dumps(inputs))
            run = runner(options)
        finally:
            sys.stdin = original
        # Clock helpers are in the scratch build. All other requests use the actual original Release server.
        run.bin = binary
        auth.require(run.db == NAMES[module] and run.settings["database"]["name"] == run.db, "wrong replay target")
        auth.require(run.sql("SELECT DB_NAME();") == NAMES[module], "replay identity")
        if module == "Auth":
            run.run()
            groups = run.total
        else:
            case = "review_cases.py" if suite == "review" else (
                "e2e/http_cases.py" if module == "BusinessE2E" else module.lower() + "/http_cases.py")
            file = stage / "tests" / case
            sys.path.insert(0, str(file.parent))
            try:
                exercise = runpy.run_path(str(file))["exercise"]
                run.start()
                exercise(run)
            finally:
                run.stop()
                sys.path.pop(0)
            run.finish()
            groups = run.groups
        auth.require(server_hash == sha(binary / "LibraryServer.exe"), "Release binary changed")
        key = "review" if suite == "review" else module.lower()
        summary["suites"][key] = {"database": run.db, "groups": groups, "requests": len(run.events),
                                   "schemaChecks": len(run.checks), "counts": rollup(run.events)}
        (stage / (key + ".txt")).write_bytes((run.folder / "results.txt").read_bytes())
        if module == "BusinessE2E" and suite == "http":
            (stage / "cases.json").write_bytes((run.folder / "cases.json").read_bytes())

    failures = []
    for module in MODULES:
        print("Preparing", NAMES[module], flush=True)
        inputs = credentials(binary, module, project, nonce)
        for suite in (("http", "review") if module == "BusinessE2E" else ("http",)):
            try:
                run_suite(module, suite, inputs)
            except Exception as error:
                frames = traceback.extract_tb(error.__traceback__)
                message = str(error) if isinstance(error, AssertionError) else ""
                if any(x in message for x in inputs.values()) or re.search(r"[A-Za-z0-9_-]{32}", message):
                    message = "[withheld]"
                detail = (module, suite, type(error).__name__, message,
                          [(Path(f.filename).name, f.lineno) for f in frames[-7:]])
                print("FAILED", detail, flush=True)
                failures.append(detail)
            (stage / "replay.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf8")
        inputs.clear()
    if failures:
        raise SystemExit("Failed suites: " + str(len(failures)))
    print("All six suites passed.")


if __name__ == "__main__":
    main()
