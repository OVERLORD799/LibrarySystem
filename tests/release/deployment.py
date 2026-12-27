"""Independent R5 packaging checks. Only launch a private copy on IPv4 loopback."""
import argparse
from hashlib import sha256
from http.client import HTTPConnection
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[2]


def require(value, reason):
    if not value:
        raise AssertionError(reason)


def fingerprint(path):
    return {f.relative_to(path): sha256(f.read_bytes()).digest()
            for f in path.rglob('*') if f.is_file()}


def serve_probe(port):
    client = HTTPConnection('127.0.0.1', port, timeout=6)
    try:
        client.request('GET', '/api/health')
        reply = client.getresponse()
        return reply.status, json.loads(reply.read())
    finally:
        client.close()


def run(program, database, wrong_only):
    package = program.resolve(strict=True)
    # Distinguish an existing, empty DB from login failure or an unreachable instance.
    check = subprocess.run(['sqlcmd','-S',r'.\SQLEXPRESS','-E','-C','-b','-l','5','-d',
                            'LibrarySystem_R5_QA_Wrong','-h','-1','-W','-Q',
                            "SET NOCOUNT ON; SELECT COUNT(*) FROM sys.tables WHERE is_ms_shipped=0"],
                           capture_output=True, timeout=10, creationflags=subprocess.CREATE_NO_WINDOW)
    require(check.returncode == 0 and check.stdout.strip() == b'0', 'Expected a reachable, empty control DB')
    print('QA-A04 precondition reachable empty control DB, user tables=0')
    before = fingerprint(package)
    for exe in ('scripts/LibraryLauncher.exe', 'server/LibraryServer.exe'):
        print(exe, 'SHA256', before[Path(exe)].hex().upper())
    run_id = uuid4().hex[:12]
    sandbox = ROOT / 'build' / 'release_qa' / run_id / '还原 验收'
    require(not sandbox.is_relative_to(package), 'Test folder must be separate')
    shutil.copytree(package, sandbox)
    require(fingerprint(sandbox) == before, 'Copy mismatch')
    print('Deployment id', run_id, 'files', len(before), 'db', database)
    config = sandbox / 'config/server.json'
    data = json.loads(config.read_text('utf-8-sig'))
    require(data['database']['name'] == 'LibrarySystem' and data['database']['server'] == r'.\SQLEXPRESS'
            and data['database']['trustedConnection'] is True, 'Not a clean default program')
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    data['http']['port'] = port
    data['database']['name'] = database
    exe = sandbox / 'scripts/LibraryLauncher.exe'
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(
           ('QT', 'VS', 'VC', 'CMAKE', 'QML', 'PYTHON', 'CODEX'))}
    env['PATH'] = os.environ['SystemRoot'] + '\\System32;' + os.environ['SystemRoot']

    def configure(db=database):
        require(db in (database, 'LibrarySystem_R5_QA_Wrong', 'Missing_' + run_id), 'Unexpected DB')
        data['database']['name'] = db
        config.write_text(json.dumps(data), encoding='utf8')

    def launch(stop=False):
        action = '--stop' if stop else '--server-only'
        outcome = subprocess.run([exe, action, '--quiet'], capture_output=True, timeout=30,
                                 cwd=ROOT / 'build', env=env, creationflags=subprocess.CREATE_NO_WINDOW)
        return outcome.returncode

    def offline():
        with socket.socket() as s:
            s.settimeout(2)
            return s.connect_ex(('127.0.0.1', port)) != 0

    failed = []
    try:
        configure('LibrarySystem_R5_QA_Wrong')
        empty = launch()
        if empty == 0:
            http_status, state = serve_probe(port)
            print('FAIL QA-A04 empty database accepted; launcher=0 health=', http_status,
                  'databaseUp=', state.get('database') == 'up', flush=True)
            failed.append('QA-A04')
        else:
            require(empty == 6 and offline(), 'Wrong DB was not rejected cleanly')
            print('PASS QA-A04 existing empty database rejected before GUI')
        require(launch(True) == 0 and offline(), 'Wrong DB shutdown')
        if not wrong_only:
            configure()
            held = config.with_suffix('.held')
            config.rename(held)
            require(launch() == 3 and offline(), 'No config')
            held.rename(config)
            for key, value in [('name', None), ('driver', 'Unknown'), ('trustedConnection', False)]:
                previous = data['database'][key]
                data['database'][key] = value
                config.write_text(json.dumps(data), encoding='utf-8')
                require(launch() == 3 and offline(), 'Invalid setting')
                data['database'][key] = previous
            print('PASS QA-A01 missing config, wrong driver name, null DB and nonintegrated auth rejected')
            configure('Missing_' + run_id)
            require(launch() == 6 and offline(), 'Missing DB')
            data['database']['server'] = r'.\R5_UNAVAILABLE_' + run_id[:6]
            configure()
            require(launch() == 6 and offline(), 'Unreachable local instance')
            data['database']['server'] = r'.\SQLEXPRESS'
            configure()
            print('PASS QA-A02 nonexistent database and absent local instance left no listener')
            with socket.socket() as occupied:
                occupied.bind(('127.0.0.1', port))
                occupied.listen(4)
                occupied.settimeout(.25)
                require(launch() == 5 and launch(True) == 0, 'Foreign listener not protected')
                try:
                    other, _ = occupied.accept()
                except TimeoutError:
                    pass
                else:
                    other.close()
                    raise AssertionError('Foreign listener received traffic')
                require(not offline(), 'Foreign listener was stopped')
            print('PASS QA-A03 occupied port refused without contacting foreign process')
            require(offline(), 'Port still busy')
            require(launch() == 0 and launch() == 0, 'Fresh and repeated launch')
            require(serve_probe(port) == (200, {'database':'up', 'status':'ok'}), 'Health')
            configure('Missing_' + run_id)
            require(launch() == 8 and serve_probe(port)[0] == 200, 'Changed config')
            require(launch(True) == 0 and offline() and launch(True) == 0, 'Idempotent stop')
            configure()
            require(launch() == 0 and serve_probe(port)[0] == 200, 'Restart after stop')
            print('PASS QA-A05 stripped PATH, Chinese+space, repeat start/stop, config change and restart')
    finally:
        require(launch(True) == 0 and offline(), 'Cleanup of our own service')
        require(fingerprint(package) == before, 'Original deployment changed')
        print('Deployment evidence original unchanged; service offline')
    require(not failed, ','.join(failed))


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('program', type=Path)
    cli.add_argument('--database', choices=['LibrarySystem_R5_QA','LibrarySystem_R5_QA_Final','LibrarySystem_R5_QA_Named'],
                     default='LibrarySystem_R5_QA')
    cli.add_argument('--wrong-only', action='store_true')
    args = cli.parse_args()
    try:
        run(args.program, args.database, args.wrong_only)
    except AssertionError as exc:
        print('FAILED', exc)
        sys.exit(1)
    except Exception as exc:
        print('ERROR', type(exc).__name__, 'line', exc.__traceback__.tb_lineno)
        sys.exit(2)
