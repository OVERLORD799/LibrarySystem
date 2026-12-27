"""Check the supplied candidate, then provision an isolated archive copy for actual Windows UIA."""
import argparse
from hashlib import sha256
import json
from pathlib import Path, PurePosixPath
import re
import socket
import stat
import tempfile
from zipfile import ZipFile

from member_checks import confirm_alias, load_member

ROOT = Path(__file__).resolve().parents[2]
NAME = 'LibrarySystem_R5_Candidate'
PROGRAM = '03_程序/可运行程序'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument('archive', type=Path)
    cli.add_argument('expected')
    cli.add_argument('--member-file',type=Path)
    cli.add_argument('--run', required=True, help='New ignored run name')
    args = cli.parse_args()
    require(re.fullmatch('[a-z0-9_]{1,30}',args.run), 'Bad run name')
    record = ROOT / 'build/release_qa' / args.run
    record.mkdir(parents=True,exist_ok=False)
    digest = sha256(args.archive.read_bytes()).hexdigest()
    require(digest == args.expected.lower(), 'Unapproved candidate')
    target = 'LibrarySystem_R5_QA_Final'
    if args.member_file:
        confirm_alias(args.archive,load_member(args.member_file))
        target = 'LibrarySystem_R5_QA_Named'
        print('PASS named alias matches standard ZIP')
    print('ZIP SHA256', digest, 'bytes',args.archive.stat().st_size)
    tmp = Path(tempfile.mkdtemp(prefix='书库 QA ')).resolve()
    require(not tmp.is_relative_to(ROOT) and not tmp.is_relative_to(args.archive.resolve().parents[1]),
            'Create a fresh outside directory')
    with ZipFile(args.archive) as z:
        seen = set()
        for item in z.infolist():
            p = PurePosixPath(item.filename)
            require(p.parts[0] == NAME and '..' not in p.parts and not item.is_dir() and
                    not stat.S_ISLNK(item.external_attr >> 16) and not re.search(r'[\\:]',item.filename)
                    and not any(part.endswith(('.',' ')) for part in p.parts)
                    and str(p)==item.filename and str(p).casefold() not in seen,'Unsafe ZIP entry')
            seen.add(str(p).casefold())
            require(not set(part.lower() for part in p.parts) & {'.git','secrets','build','out','.vs','debug'}
                    and not re.search(r'(?i)\.(pptx|pdb|obj|ilk|mdf|ldf|dpapi|tmp|zip|rar)$',p.name),
                    'Excluded material found')
        require(z.testzip() is None,'Bad archive CRC')
        z.extractall(tmp / '原样')
        z.extractall(tmp / '桌面')
    original = tmp / '原样' / NAME
    desktop = tmp / '桌面' / NAME
    sums = (original/'SHA256SUMS.txt').read_text('utf-8-sig').splitlines()
    manifest = {path:value for value,path in (line.split('  ',1) for line in sums)}
    require(len(sums)==len(manifest)==len(seen)-1 and list(f for f in manifest if f.endswith('.bak'))==
            ['02_数据库备份/LibrarySystem.bak'],'Unexpected manifest')
    for path in [original,desktop]:
        files = {f.relative_to(path).as_posix():sha256(f.read_bytes()).hexdigest() for f in path.rglob('*')
                 if f.is_file() and f.name!='SHA256SUMS.txt'}
        require(files==manifest, 'Mismatched extracted file')
    print(f'PASS CRC and SHA256 for two external Chinese/space paths: {len(seen)} entries, {len(sums)} payloads each')
    settings = desktop / PROGRAM / 'config/server.json'
    data = json.loads(settings.read_text('utf-8-sig'))
    require(data['database']['name']=='LibrarySystem' and data['database']['server']==r'.\SQLEXPRESS' and
            data['database']['trustedConnection'] is True,'Wrong default candidate')
    data['database']['name']=target
    with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as s:
        s.bind(('127.0.0.1',0))
        data['http']['port']=s.getsockname()[1]
    settings.write_text(json.dumps(data),encoding='utf-8')
    (record/'external.txt').write_text(str(tmp), encoding='utf-8')
    print(f'PASS only the desktop copy reconfigured: DB={target}, loopback port', data['http']['port'])


if __name__ == '__main__':
    main()
