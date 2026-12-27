"""Reconcile the R4 report with archived observations. No database or server access."""
import argparse
import json
import re
import subprocess
from collections import Counter
from pathlib import Path

from stage import MANIFEST, ROOT

TEST = ROOT / 'docs/06_testing'
ARCHIVE = TEST / 'evidence/swarm'
RAW = ROOT / 'build/verification/swarm'


def read(path):
    return path.read_text(encoding='utf-8-sig')


def rows(source, key):
    return [line[2:-2].split(' | ') for line in source.splitlines()
            if re.match(r'^\| ' + key + r' \|', line)]


def original(name):
    path = (RAW / name).resolve()
    assert path.is_relative_to(RAW.resolve()) and path.is_file(), name
    return path


def check_report(report):
    assert re.findall(r'^## 20\.(\d+) ', report, re.M) == [str(i) for i in range(1, 13)]
    criteria = rows(report, r'AC-\d+')
    assert [r[0] for r in criteria] == [f'AC-{i:02}' for i in range(1, 51)]
    assert all(len(r) == 5 and all(r) and r[2] == 'PASS' and '](' in r[-1] for r in criteria)
    cases = rows(read(TEST / 'test_cases.md'), r'[A-Z0-9]+-\d+')
    assert len(cases) == len({r[0] for r in cases}) == 80
    assert Counter(r[-1] for r in cases) == {'PASS': 75, 'PARTIAL': 1, 'NOT RUN': 4}
    assert {r[0] for r in cases if r[-1] == 'PARTIAL'} == {'IT-03'}
    assert {r[0] for r in cases if r[-1] == 'NOT RUN'} == {'DB-06', 'UI-08', 'E2E-03', 'E2E-04'}
    defects = rows(read(TEST / 'swarm_defects.md'), r'REV-\d+')
    assert {r[0] for r in defects} == {f'REV-{i:02}' for i in range(1, 13)}
    assert len(defects) == 12 and all(r[-1] == 'PASS' for r in defects)
    print('12 sections, 50 decisions, 80 cases (75 PASS, 1 PARTIAL, 4 NOT RUN), 12 verified fixes.')


def check_requests(report, compare_local):
    operations = json.loads(read(ARCHIVE / 'operations.json'))
    cases = json.loads(read(ARCHIVE / 'cases.json'))
    assert set(operations) == {'books', 'readers', 'loans', 'boundaries', 'e2e'}
    for suite, events in operations.items():
        results = read(ARCHIVE / (suite + '.txt'))
        summary = re.search(r'PASS groups=(\d+) requests=(\d+) response schemas=(\d+)', results)
        assert summary and len(events) == int(summary[2]), suite
        assert len({tuple(e) for e in events}) == int(summary[3]), suite
        if compare_local:
            folder = re.search(r'^=== (.+)/results\.txt ===$', results, re.M)[1]
            assert events == json.loads(read(original(folder + '/operations.json'))), suite
            if suite == 'e2e':
                assert cases == json.loads(read(original(folder + '/cases.json')))
    scenarios = rows(report, r'E2E-[A-H]')
    assert [r[0] for r in scenarios] == ['E2E-' + letter for letter in 'ABCDEFGH']
    assert set(cases) == {r[0] for r in scenarios}
    for key, _, count, _, status in scenarios:
        assert int(count) == cases[key]['requests'] and status == cases[key]['status'] == 'PASS', key
    assert sum(c['requests'] for c in cases.values()) + 1 == len(operations['e2e']) == 143  # startup probe
    paths = {tuple(MANIFEST['routes'][k].split()[:2]): k for k in MANIFEST['stages']['R4']['implemented']}
    api = rows(report, '(?:GET|POST|PUT|DELETE)')
    assert len(paths) == len(api) == 36
    for row in api:
        op = paths.pop((row[0], row[1].strip(chr(96))))
        assert len(row) == 8 and row[-1] == 'PASS', op
        assert '::' + ('check' if op == 'getHealth' else op) + ']' in row[4], op
        errors = [s for k, s in operations['boundaries'] if k == op and 400 <= s < 600]
        successes = [s for k, s in operations['e2e'] if k == op and 200 <= s < 300]
        assert successes and errors.count(413) == 2 and errors.count(415) == 1, op
        assert f'[{len(successes)} / {len(errors)}]' in row[6], op
    pairs = Counter(tuple(event) for suite in operations.values() for event in suite)
    assert len(pairs) == 259 and sum(pairs.values()) == 1067
    print('36 API operations matched, 8 end-to-end cases, 1067 requests and 259 operation/status pairs.')


def check_database(report):
    tables = [s.split('|') for s in read(ARCHIVE / 'snapshot.txt').splitlines() if s.startswith('LibrarySystem_')]
    assert len(tables) == len({r[0] for r in tables}) == 10
    assert all(t[-4] == t[-3] and t[-2:] == ['0', '0'] for t in tables)
    metadata = read(ARCHIVE / 'metadata.txt')
    business = rows(report, r'LibrarySystem_Test_[A-Za-z0-9]+')
    assert len(business) == 4 and {r[0] for r in business} == set(MANIFEST['stages']['R4']['businessFixtures'])
    for row in business:
        db = row[0]
        counts = next(t for t in tables if t[0] == db)
        assert row[1:8] == counts[2:9], db
        borrowed, cancelled, returned = map(int, row[8].split(' / '))
        assert borrowed == int(counts[9]) and int(row[6]) - borrowed == int(row[9]), db
        assert borrowed + cancelled + returned == int(row[7]), db
        segment = metadata.split('DB-12: ' + db + ' metadata', 1)[1].split('===', 1)[0]
        states = dict(re.findall(r"'(BORROWED|CANCELLED|RETURNED)': '(\d+)'", segment))
        assert states == {'BORROWED': str(borrowed), 'CANCELLED': str(cancelled), 'RETURNED': str(returned)}, db
    print('10 SQL count snapshots, 4 business database tables, loan states and inventory matched.')


def check_images(report, compare_local):
    pictures = dict(line.split(' = ') for line in read(ARCHIVE / 'screenshots.txt').splitlines())
    assert len(pictures) == 28 and set(pictures) == {p.name for p in (ARCHIVE / 'gui').glob('*.png')}
    for name, source in pictures.items():
        data = (ARCHIVE / 'gui' / name).read_bytes()
        assert data.startswith(b'\x89PNG\r\n\x1a\n') and report.count('evidence/swarm/gui/' + name + ')') == 2
        if compare_local:
            assert data == original(source).read_bytes(), name
    print('28 Qt PNG files and links.' + (' All byte-identical to the originals.' if compare_local else ''))


def check_original_text():
    sections = 0
    for path in sorted(ARCHIVE.glob('*.txt')):
        if path.name in {'files.txt', 'checks.txt', 'screenshots.txt'}:
            continue
        parts = re.split(r'^=== (.+?) ===\n', read(path), flags=re.M)
        assert parts[0] == '' and len(parts) > 1, path
        for header, text in zip(parts[1::2], parts[2::2]):
            filename = header.removesuffix(' (excerpts)')
            data = original(filename).read_bytes()
            decoded = data.decode('utf16' if data.startswith(b'\xff\xfe') else 'utf-8-sig')
            source = [line.rstrip() for line in decoded.splitlines()]
            if header == filename:
                assert '\n'.join(source).strip() == text.strip(), filename
            else:
                remaining = iter(source)
                for line in text.strip().splitlines():
                    assert any(s.strip() == line.strip() for s in remaining), filename
            sections += 1
    print('Original text records and ordered excerpts matched:', sections)


def main():
    if not __debug__:
        raise SystemExit('Run without -O to enable assertions')
    parser = argparse.ArgumentParser()
    parser.add_argument('--compare-local', action='store_true', help='Also require original local R4 artifacts')
    parser.add_argument('--check-index', action='store_true', help='Compare the current staged tree to the R4 file list')
    parser.add_argument('--check-baseline', action='store_true', help='Reconcile the frozen v1.0.0 tree')
    args = parser.parse_args()
    report = read(TEST / 'swarm_verification.md')
    check_report(report)
    check_requests(report, args.compare_local)
    check_database(report)
    check_images(report, args.compare_local)
    if args.compare_local:
        check_original_text()
    if args.check_baseline:
        files = subprocess.check_output(['git', '-C', str(ROOT), '-c', 'core.quotepath=false', 'diff',
                                         '--name-status', 'da78bd0', 'v1.0.0']).decode('utf8').splitlines()
        assert files == read(ARCHIVE / 'files.txt').splitlines()[1:]
        print('File list matches the approved v1.0.0:', len(files))
    if args.check_index:
        files = subprocess.check_output(['git', '-C', str(ROOT), '-c', 'core.quotepath=false', 'diff',
                                         '--cached', '--name-status', 'da78bd0']).decode('utf8').splitlines()
        assert files == read(ARCHIVE / 'files.txt').splitlines()[1:]
        print('File list matches the index:', len(files))
    print('R4 evidence cross-check PASS')


if __name__ == '__main__':
    main()
