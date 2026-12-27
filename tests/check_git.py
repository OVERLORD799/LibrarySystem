"""Read-only checks of both Git's index and the candidate working tree. No secret values in output."""
import argparse
import io
import re
import subprocess
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PRIVATE = re.compile(r'''(?ix)
    \b(?:password|initialPassword|pwd|secret|accessToken|token|api[_-]?key|client_secret|private_key)
    ['"]?\s*[:=]\s*["']?([^\s,;"'{}<>]{3,})
    |-----BEGIN\s+.*PRIVATE\s+KEY
    |(?:ghp_|github_pat_|sk-proj-|AKIA)[a-z0-9_-]{16,}
    |(?:Basic|Bearer)\s+[A-Za-z0-9_\-./+=]{16,}
    |://[^/\s]+:[^/\s]+@
    |\$argon2(?:id|i|d)\$|\$2[aby]\$\d\d\$
''')
SAFE_VALUES = {'example-only-not-a-token', 'std::nullopt', 'null', 'None'}
IGNORED = ('build/deps/httplib.h', 'build/cache.zip', 'out/a.exe', 'x.obj', 'x.pdb',
           'debug.dll', 'a.log', 'a.tmp', 'local.key', '.env', '.env.test',
           'config/server.local.json', 'config/admin.private.json', 'config/secret.txt',
           'secrets/token.txt', 'database/backups/dump.bak', 'a.mdf', 'a.ldf', 'a.bak')
KEEP = ('config/server.example.json', '.vscode/tasks.json', 'database/backups/.gitkeep',
        'docs/06_testing/evidence/round1_execution.txt', 'main.cpp')


def git(*args, data=None):
    return subprocess.check_output(['git', '-C', str(ROOT), *args], input=data)


def text(*args):
    return git(*args).decode('utf-8').strip()


def inspect(name, blob):
    if name.endswith('.pptx'):
        with zipfile.ZipFile(io.BytesIO(blob)) as archive:
            for member in archive.namelist():
                if member.endswith(('.xml', '.rels')):
                    inspect(name + '/' + member, archive.read(member))
        return
    if name.endswith('.png'):
        assert blob.startswith(b'\x89PNG\r\n\x1a\n'), name
        return
    for number, line in enumerate(blob.decode('utf-8-sig').splitlines(), 1):
        for match in PRIVATE.finditer(line):
            if match[1] not in SAFE_VALUES:
                raise ValueError(f'Check possible credential at {name}:{number} (value withheld)')


def check_paths():
    candidates = (*IGNORED, *KEEP)
    ignored = set(text('check-ignore', '--no-index', '--', *candidates).splitlines())
    assert ignored == set(IGNORED), ignored ^ set(IGNORED)
    entries = git('ls-files', '--stage', '-z').decode('utf8').split('\0')[:-1]
    objects = {}
    for entry in entries:
        meta, name = entry.split('\t', 1)
        _, oid, stage = meta.split()
        assert stage == '0', name
        objects[name] = oid
    assert set(KEEP) <= set(objects)
    pending = set(git('ls-files', '--others', '--exclude-standard', '-z').decode('utf8').split('\0')[:-1])
    paths = set(objects) | pending
    for name in sorted(paths):
        assert not re.search(r'(?i)\.(exe|obj|dll|pdb|lib|log|tmp|zip|7z|bak|trn|ldf|mdf|ndf|pem|key|pfx|p12|secret|local\.json|private\.json)$|^(build|secrets)/|(^|/)\.env($|\.)', name), name
        if name.startswith('config/'):
            assert name.endswith('/.gitkeep') or '.example' in name, name
        file = ROOT / name
        assert file.is_file() and not file.is_symlink(), name
        inspect(name, file.read_bytes())
    if objects:
        stream = io.BytesIO(git('cat-file', '--batch', data=('\n'.join(objects.values()) + '\n').encode()))
        for name, oid in objects.items():
            actual, kind, size = stream.readline().split()
            assert actual.decode() == oid and kind == b'blob', name
            inspect('index/' + name, stream.read(int(size)))
            assert stream.read(1) == b'\n'
    print(f'Ignore probes {len(IGNORED)} excluded, {len(KEEP)} retained. '
          f'Index {len(objects)}, untracked {len(pending)}, candidate paths {len(paths)}, '
          f'PNG files for visual review {sum(p.endswith(".png") for p in paths)}. No credential matches.')
    return paths


def check_revision(paths):
    base = text('rev-parse', 'v0.1.0^{commit}')
    assert base == text('rev-parse', 'main')
    assert text('branch', '--show-current') == 'feature/design-sync'
    assert set(text('for-each-ref', '--format=%(refname:short)', 'refs/heads').splitlines()) == {
        'main', 'feature/design-sync'}
    assert not text('remote')
    git('merge-base', '--is-ancestor', base, 'HEAD')
    assert not text('rev-list', '--merges', 'v0.1.0..HEAD')
    historical = set(git('ls-tree', '-r', '--name-only', '-z', base).decode('utf8').split('\0')[:-1])
    assert historical <= paths, historical - paths
    protected = [f for f in historical if f.startswith(('docs/06_testing/', 'src/client/', 'cmake/'))
                 or f.endswith(('.cpp', '.ui', '.pptx')) and not f.startswith('tests/')]
    protected += ['.vscode/tasks.json', 'CMakeLists.txt', 'CMakePresets.json', 'tests/health_service_test.cpp']
    for args in ([], ['--cached']):
        assert not git('diff', *args, '--name-only', base, '--', *protected)
        changed = set(git('diff', *args, '--name-only', '-z', base, '--', 'src', 'include')
                      .decode('utf8').split('\0')[:-1])
        changed.update(f for f in paths - historical if f.startswith(('src/', 'include/')))
        allowed = {'src/server/CMakeLists.txt', 'include/library/domain.hpp',
                   *(f'src/server/{m}/contracts.hpp' for m in ('auth', 'books', 'readers', 'loans'))}
        assert changed <= allowed, changed - allowed
    print(f'R2-A: main = v0.1.0 = {base}, feature/design-sync descends from baseline. '
          f'{len(historical)} original paths retained. R1 evidence and application sources protected. '
          'No merges or remotes.')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run without -O to enable assertions')
    parser = argparse.ArgumentParser()
    parser.add_argument('--r2a', action='store_true', help='Also check the R2-A review branch and scope')
    args = parser.parse_args()
    files = check_paths()
    if args.r2a:
        check_revision(files)
    print('GIT-01 PASS')
