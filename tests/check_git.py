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
           'secrets/token.txt', 'secrets/integration.dpapi', 'dev.dpapi', 'database/backups/dump.bak', 'a.mdf', 'a.ldf', 'a.bak')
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
        assert not re.search(r'(?i)\.(exe|obj|dll|pdb|lib|log|tmp|zip|7z|bak|trn|ldf|mdf|ndf|pem|key|pfx|p12|secret|dpapi|local\.json|private\.json)$|^(build|secrets)/|(^|/)\.env($|\.)', name), name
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


def check_auth(paths):
    base = text('rev-parse', 'v0.2.0^{commit}')
    r1 = '034df1a421320289bfb5a9e40166a7022c31dfc9'
    design = '8b36559ad57c8bba3bd18d6537e516f07368673c'
    report = '42df81d9cfdd0b95d9c56d9b50f8315f1acf7ff2'
    assert text('rev-parse', 'v0.1.0^{commit}') == r1
    assert text('rev-parse', 'feature/design-sync') == report
    assert text('rev-parse', report + '^') == design and text('rev-parse', design + '^') == r1
    assert text('rev-parse', 'main') == base
    assert text('show', '-s', '--format=%P', base).split() == [r1, report]
    git('diff', '--exit-code', base, report)
    git('merge-base', '--is-ancestor', base, 'HEAD')
    assert text('branch', '--show-current') == 'feature/auth'
    assert not text('rev-list', '--merges', base + '..HEAD') and not text('remote')
    original = set(git('ls-tree', '-r', '--name-only', '-z', base).decode('utf8').split('\0')[:-1])
    assert original <= paths, original - paths
    protected = [f for f in original if f.startswith(('docs/06_testing/evidence/', 'docs/06_testing/round',
        'database/scripts/04', '.vscode/')) or f.endswith(('.pptx', '.png'))]
    protected += ['main.cpp', 'src/client/health_window.ui', 'tests/health_service_test.cpp',
                  'tests/migration.ps1', 'CMakePresets.json']
    for args in ([], ['--cached']):
        assert not git('diff', *args, '--name-only', base, '--', *protected)
    for path in paths:
        if path.startswith(('src/server/books/', 'src/server/readers/', 'src/server/loans/')):
            assert path.endswith(('/contracts.hpp', '/.gitkeep')) and path in original, path

    blobs = check_history(base)
    print(f'R2-B: main = v0.2.0 = {base}, both parents and reviewed tree verified. '
          f'{len(original)} initial paths retained, {len(set(protected))} unchanged. '
          f'{blobs} historical R2-B blobs checked. No feature merges or remotes.')



def check_history(base):
    # 工作区扫描无法发现后来已被替换的内容，逐个检查本阶段提交产生的历史对象。
    objects = {}
    for entry in text('rev-list', '--objects', base + '..HEAD').splitlines():
        oid, _, name = entry.partition(' ')
        objects[oid] = name
    stream = io.BytesIO(git('cat-file', '--batch', data=('\n'.join(objects) + '\n').encode()))
    blobs = 0
    for oid, name in objects.items():
        actual, kind, size = stream.readline().split()
        assert actual.decode() == oid
        raw = stream.read(int(size))
        assert stream.read(1) == b'\n'
        if kind == b'blob':
            assert not name.endswith('.dpapi') and not name.startswith(('secrets/', 'build/')), name
            inspect('history/' + name, raw)
            blobs += 1
        elif kind == b'commit':
            inspect('commit/' + oid, raw)
    return blobs


def check_business(paths):
    auth = 'da78bd0b1f7526e3f56dca24994d0aa6f000d1ad'
    design = '08ce2665e40bd8f190d5555103f01fad0bbae41f'
    assert text('rev-parse', 'main') == text('rev-parse', 'v0.2.0^{commit}') == design
    assert text('rev-parse', 'feature/auth') == auth
    assert text('rev-parse', 'v0.1.0^{commit}') == '034df1a421320289bfb5a9e40166a7022c31dfc9'
    assert text('rev-parse', 'feature/design-sync') == '42df81d9cfdd0b95d9c56d9b50f8315f1acf7ff2'
    assert text('branch', '--show-current') in {
        'integration/business', 'feature/books', 'feature/readers', 'feature/loans', 'test/business'}
    assert not text('remote')
    git('merge-base', '--is-ancestor', design, auth)
    git('merge-base', '--is-ancestor', auth, 'HEAD')
    original = set(git('ls-tree', '-r', '--name-only', '-z', auth).decode('utf8').split(chr(0))[:-1])
    assert original <= paths, original - paths
    protected = [p for p in original if p.startswith(('.vscode/', 'docs/06_testing/evidence/',
        'docs/06_testing/round', 'database/scripts/04')) or p.endswith(('.pptx', '.png', '.drawio'))]
    protected += ['main.cpp', 'src/client/health_window.ui', 'tests/health_service_test.cpp',
                  'tests/migration.ps1', 'CMakePresets.json']
    for args in ([], ['--cached']):
        assert not git('diff', *args, '--name-only', auth, '--', *protected)
    blobs = check_history(design)
    print(f'Business: main/v0.2.0 and feature/auth verified, {len(original)} paths retained, '
          f'{len(protected)} protected, {blobs} historical blobs checked. No remotes.')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run without -O to enable assertions')
    parser = argparse.ArgumentParser()
    parser.add_argument('--r2a', action='store_true', help='Also check the R2-A review branch and scope')
    parser.add_argument('--r2b', action='store_true', help='Also check the R2-B branch and history')
    parser.add_argument('--business', action='store_true', help='Check business integration and R2-B history')
    args = parser.parse_args()
    files = check_paths()
    if args.r2a:
        check_revision(files)
    if args.r2b:
        check_auth(files)
    if args.business:
        check_business(files)
    print('GIT-01 PASS')
