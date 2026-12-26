"""Shared, reviewed expectations. Read historical files directly from the local tag."""
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = json.loads((ROOT / 'tests/baselines.json').read_text(encoding='utf8'))
CURRENT = MANIFEST['current']


class Baseline:
    def __init__(self, name):
        self.name = name
        self.expected = MANIFEST['stages'][name]
        self.tag = self.expected.get('tag') if name != CURRENT else None
        if name != CURRENT and not self.tag:
            raise ValueError('Historical stage needs a reviewed local tag')
        self.files = set()
        if self.tag:
            self.files = set(self.git('ls-tree', '-r', '--name-only', '-z', self.tag).split('\0'))

    @staticmethod
    def git(*args):
        return subprocess.check_output(['git', '-C', str(ROOT), *args]).decode('utf-8-sig')

    def read(self, path):
        path = ROOT / path
        if self.tag:
            return self.git('show', self.tag + ':' + path.relative_to(ROOT).as_posix())
        return path.read_text(encoding='utf-8-sig')

    def exists(self, path):
        if not self.tag:
            return path.exists()
        key = path.relative_to(ROOT).as_posix()
        return key in self.files or any(p.startswith(key + '/') for p in self.files)

    def documents(self):
        if self.tag:
            return [ROOT / f for f in sorted(self.files) if f.endswith('.md')]
        return [ROOT / 'README.md', ROOT / 'AGENTS.md', *sorted((ROOT / 'docs').rglob('*.md'))]

    def expected_ids(self):
        return {f'{kind}-{i:03}' for kind, count in self.expected['requirements'].items()
                for i in range(1, count + 1)}
