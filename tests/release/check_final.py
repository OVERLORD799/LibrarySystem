"""Post-run checks for the exact external extraction, using only the dedicated QA restore."""
import argparse
from hashlib import sha256
from pathlib import Path
import re
import subprocess
from zipfile import ZipFile

import pymupdf

from audit_evidence import read, require
from extract import NAME, PROGRAM, ROOT


def inspect_artifacts(folder, project):
    source = folder / '03_程序/项目源代码'
    files = [p.relative_to(source) for p in source.rglob('*') if p.is_file() and p.name != '源代码构建说明.txt']
    for rel in files:
        require(read(source / rel)==read(project / rel),'Source mismatch')
    for root in ('src','include'):
        require(all(p.relative_to(project) in files for p in (project / root).rglob('*')
                    if p.is_file() and p.name!='.gitkeep'), 'Incomplete application source')
    print('PASS packaged source files agree with integration tree after newline normalization:',len(files))
    for rel,n in [('01_设计文档/图书管理系统设计及开发.pdf',30),('02_数据库备份/数据库恢复说明.pdf',2),
                  ('03_程序/程序使用说明.pdf',3)]:
        with pymupdf.open(folder / rel) as pdf:
            require(len(pdf)==n and all(page.get_text().strip() and page.get_pixmap().width for page in pdf),
                    'Unreadable PDF')
    print('PASS readable PDFs: report 30, database 2, user guide 3 pages')
    count, qt, labels, upstream = 0, 0, 0, set()
    client = folder / PROGRAM / 'client'
    sdk = project / 'build/deps/qt-6.12.1'
    for item in folder.rglob('*'):
        if not item.is_file() or item.suffix in ('.bak','.xz'):
            continue
        if item.suffix=='.docx':
            with ZipFile(item) as word:
                raw = b'\n'.join(word.read(n) for n in word.namelist() if n.endswith(('.xml','.rels')))
        elif item.suffix=='.pdf':
            with pymupdf.open(item) as pdf:
                raw = ('\n'.join(p.get_text() for p in pdf)+str(pdf.metadata)).encode()
        else:
            raw = item.read_bytes().replace(b'\x00',b'')
        require(not re.search(rb'(?i)\$argon2id\$v=\d+\$m=\d+|bearer\s+[A-Za-z0-9_.=-]{28,}'
                              rb'|\.codex[\\/]|(?:password|pwd)=[^;\s]{8,}',
                              raw), 'Unexpected credential or private path pattern')
        if item.suffix=='.dll' and item.name.lower().startswith('q'):
            ref = sdk / ('bin' if item.parent==client else 'plugins/'+item.parent.name) / item.name
            require(item.read_bytes()==ref.read_bytes(), 'Unexpected Qt binary')
            upstream.add(item)
        banners = re.findall(rb'-{5}BEGIN [A-Z ]*PRIVATE KEY',raw,re.I)
        if banners:
            # Qt Network contains four PEM parser labels. Require byte-for-byte SDK verification,
            # NUL termination and no inline key material in any occurrence.
            require(item.name=='Qt6Network.dll' and item in upstream
                    and len(banners)==4 and len(re.findall(rb'-{5}BEGIN [A-Z ]*PRIVATE KEY-----\x00',
                                                         item.read_bytes()))==4,
                    'Unverified private key marker')
            labels += len(banners)
        for profile,rest in re.findall(rb'(?i)[a-z]:[\\/]Users[\\/]([^\\/]{1,60})[\\/](.{1,160})',raw):
            require(item in upstream and profile.lower().startswith(b'qt') and b'work' in rest.lower(),
                    'Unexpected profile path')
            qt += 1
        count += 1
    require(len(upstream)==8, 'Unexpected Qt dependency set')
    print('PASS 8/8 vendor Qt DLLs agree byte-for-byte with local SDK')
    print(f'PASS targeted path and credential checks on {count} entries; {qt} upstream Qt build path markers')
    print(f'Checked {labels} NUL-terminated PEM parser labels in byte-identical Qt6Network SDK library')
    print('Backup and two upstream Qt source archives covered by file integrity check, separate from text scans')


def check_restored(original, log):
    db='LibrarySystem_R5_QA_Final'
    restore = read(log)
    digest = sha256((original/'02_数据库备份/LibrarySystem.bak').read_bytes()).hexdigest()
    for marker in [digest,'RESTORE DATABASE ['+db+'] WITH MOVE, CHECKSUM, RECOVERY PASS',
                   'DBCC CHECKDB PASS ['+db+']','BookCategories=8 Books=24 BookCopies=56',
                   'ReaderCategories=3 Readers=10 Accounts=11 Loans=13',
                   'Metadata PASS tables=7 columns=38','Schema definitions match']:
        require(marker.upper() in restore.upper(),'Missing restoration evidence')
    require(restore.count('Source/restored comparison PASS ')==7, 'Incomplete restore comparison')
    print('PASS initial restore evidence, backup SHA256, DBCC, 7 tables, 38 columns, 8/24/56/3/10/11/13 rows')
    query = """
    SET NOCOUNT ON;
    SELECT DB_NAME();
    SELECT COUNT(*) FROM dbo.BookCategories;
    SELECT COUNT(*) FROM dbo.Books;
    SELECT COUNT(*) FROM dbo.BookCopies;
    SELECT COUNT(*) FROM dbo.ReaderCategories;
    SELECT COUNT(*) FROM dbo.Readers;
    SELECT COUNT(*) FROM dbo.Accounts;
    SELECT COUNT(*) FROM dbo.Loans;
    SELECT COUNT(*) FROM dbo.Loans WHERE LoanStatus='BORROWED';
    SELECT COUNT(*) FROM dbo.Loans WHERE LoanStatus='RETURNED';
    SELECT COUNT(*) FROM dbo.Loans WHERE LoanStatus='CANCELLED';
    SELECT SUM(AvailableCopies) FROM dbo.BookInventory;
    SELECT COUNT(*) FROM dbo.Readers r FULL JOIN
       (SELECT ReaderID,LoginName FROM dbo.Accounts WHERE RoleCode='READER') a ON a.ReaderID=r.ReaderID
       WHERE r.ReaderID IS NULL OR a.ReaderID IS NULL OR r.ReaderNumber<>a.LoginName;
    SELECT COUNT(*) FROM dbo.BookCopies c WHERE CONVERT(int,c.IsBorrowed)<>
       (SELECT COUNT(*) FROM dbo.Loans l WHERE l.CopyID=c.CopyID AND l.LoanStatus='BORROWED');
    SELECT COUNT(*) FROM dbo.Loans WHERE DATEADD(day,BorrowPeriodDaysSnapshot,BorrowedAt)<>DueAt;
    SELECT COUNT(*) FROM sys.objects WHERE name LIKE 'qa[_]%';
    SELECT COUNT(*) FROM sys.triggers WHERE name='TR_Loans_PreserveHistory' AND is_disabled=0;
    """
    proc=subprocess.run(['sqlcmd','-S',r'.\SQLEXPRESS','-E','-C','-b','-d',db,'-l','5',
                         '-h','-1','-W','-Q',query],check=True,capture_output=True,timeout=12)
    cells=proc.stdout.decode('ascii').split()
    require(cells[0]==db and list(map(int,cells[1:]))==[10,27,61,5,13,14,20,6,9,5,55,0,0,0,0,1],
            'Expected one UI run followed by one API run on a clean QA_Final restore')
    print('PASS final rows BookCategories/Books/BookCopies/ReaderCategories/Readers/Accounts/Loans='+
          '/'.join(cells[1:8]))
    print('PASS final borrowed/returned/cancelled/available='+'/'.join(cells[8:12]))
    print('PASS binding/flag/term mismatches, QA object remnants, enabled history trigger='+'/'.join(cells[12:]))


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--project',type=Path,required=True)
    parser.add_argument('--run',required=True)
    parser.add_argument('--restore-log',type=Path,required=True)
    args=parser.parse_args()
    require(re.fullmatch('[a-z0-9_]{1,30}',args.run), 'Bad run name')
    ext=Path(read(ROOT/'build/release_qa'/args.run/'external.txt'))
    original=ext/'原样'/NAME
    desktop=ext/'桌面'/NAME
    manifest={path:value for value,path in (row.split('  ',1) for row in read(original/'SHA256SUMS.txt').splitlines())}
    for copy in [original,desktop]:
        changed = [name for name,digest in manifest.items() if sha256((copy/name).read_bytes()).hexdigest()!=digest]
        require(changed==([] if copy==original else [PROGRAM+'/config/server.json']), 'Unexpected file change')
    print('PASS all original payloads unchanged, only database/port configuration copy differs')
    inspect_artifacts(original,args.project)
    check_restored(original,args.restore_log)
