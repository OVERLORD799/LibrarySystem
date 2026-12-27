"""Read-only cross-checks of the independent run and of the five R4 open tests."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import subprocess
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from PIL import Image
import pymupdf

from member_checks import BASELINE, GENERIC, check_delta, check_report, load_member, test_member_guards


def require(value, message):
    if not value:
        raise AssertionError(message)


def read(path):
    data = path.read_bytes()
    return data.decode('utf-16' if data.startswith(b'\xff\xfe') else 'utf-8-sig').replace('\r\n', '\n')


def history(project, evidence):
    baseline = subprocess.check_output(
        ['git','show','v1.0.0:docs/06_testing/test_cases.md'], cwd=project).decode()
    results = {line.split('|')[1].strip():line.split('|')[-2].strip()
               for line in baseline.splitlines() if re.match(r'^\| [A-Z0-9]+-\d{2} \|',line)}
    require(Counter(results.values()) == {'PASS':75,'PARTIAL':1,'NOT RUN':4} and
            results['IT-03'] == 'PARTIAL' and
            {k for k,v in results.items() if v == 'NOT RUN'} == {'DB-06','UI-08','E2E-03','E2E-04'},
            'Historical baseline mismatch')
    print('R4 v1.0.0 80 records: 75 PASS / IT-03 PARTIAL / DB-06 UI-08 E2E-03 E2E-04 NOT RUN')
    text = read(evidence / 'fresh.txt')
    for token in ('from v0.1.0 schema and seed (synthetic only)',
                  'DB-06 PASS: 7 old projections unchanged', '5 disabled accounts',
                  'empty private pipe rejected, exit=2', 'waiting UPDATE processes=2, exits=0/5',
                  'three replays exit=5, non-sample exit=6, all versions unchanged',
                  'losing input rejected, winner and both readers authenticated'):
        require(token in text, 'Incomplete R5 regression record')
    require(re.findall(r'Rejected as expected: (\d+)',text) == ['51204','547','51200'], 'Migration evidence')
    require('Delta R4 -> R5 added [] removed []' in read(evidence / 'baseline.txt'), 'Route delta')
    print('IT-03 DB-06 reviewed: two activation waiters + replay rejection, simulated migration and 7 projections')


def api(project, log):
    routes = json.loads(read(project / 'tests/baselines.json'))['routes']
    expected = {re.sub(r'\{\w+\}','{id}',item.rsplit(' ',1)[0]) for item in routes.values()}
    text = read(log)
    entries = re.findall(r'^HTTP (\w+ /api/\S+) (\d{3}) (\d+)$',text,re.M)
    good = {path for path,status,n in entries if status in ('200','201') and int(n) > 0}
    require(len(expected) == 36 and good == expected and all(path in expected for path,_,_ in entries),
            'Different API operation set')
    ids = re.findall(r'^PASS (QA-[BCE]\d\d) ',text,re.M)
    expected_ids = {f'QA-{prefix}{i:02}' for prefix,n in [('B',2),('C',6),('E',7)] for i in range(1,n+1)}
    require(len(ids) == 15 and set(ids) == expected_ids and 'Stopped owned service' in text
            and 'FAIL' not in text, 'Missing business case or cleanup')
    require(text.count('observed sequence=1, HTTP 500 INTERNAL_ERROR') == 4 and
            text.count('SQL blocked sessions 1 then 2, HTTP ') == 4, 'Missing rollback or lock witnesses')
    requests = sum(int(n) for _,_,n in entries)
    require(f'SUMMARY passed=15 successfulRoutes=36 methodPathStatuses={len(entries)} requests={requests}'
            in text, 'HTTP count mismatch')
    print(f'Independent API: {requests} requests, {len(entries)} status combinations, 36 exact route matches, 4 faults, 4 races')


def png(path, size):
    with Image.open(path) as frame:
        require(frame.format == 'PNG' and frame.size == size, 'PNG size')
        frame.verify()


def layouts(root):
    native = read(root / 'flow/ui.txt')
    require('PASS flow' in native and 'DPR 1.25' in native and 'Desktop physical 2560x1440' in native,
            'Check native display for this run')
    print('UI-08 real 2560x1440 125%, requested six physical settings NOT RUN')
    base = {'login','login_failed','admin','admin_categories','reader','reader_catalog'}
    compact = {'compact_'+name for name in ('copies','csv','book','rule','reader','loan')}
    for x,y in [(1366,768),(1920,1080)]:
        for dpr in (1,1.25,1.5):
            folder = root / f'{x}_{dpr:.2f}'
            text = read(folder / 'ui.txt')
            width, height = int(x/dpr)-18, int(y/dpr)-80
            for flag in ('Platform windows mode layout', f'DPR {dpr:g}\n', 'PASS 6 admin entries',
                         'PASS 5 reader entries','PASS ADMIN -> READER -> ADMIN','PASS layout',
                         f'simulated {x}x{y} dpr={dpr:g} client={width}x{height}'):
                require(flag in text, f'Missing layout assertion at {folder.name}')
            shots = re.findall(r'^PNG (\w+) (\d+)x(\d+)$',text,re.M)
            expected = base | compact if (x,dpr)==(1366,1.5) else base
            require({name for name,_,_ in shots} == expected and 'FAIL' not in text,'Missing layout capture')
            for name,w,h in shots:
                size = int(w),int(h)
                png(folder / (name+'.png'),size)
                limit = int(width*dpr+.5),int(height*dpr+.5)
                require(size[0]<=limit[0] and size[1]<=limit[1] and (name not in base or size==limit),
                        'Wrong size or excess space')
            print(f'QA-F01 simulation {x}x{y} DPR {dpr:g} logical {width}x{height} PNG {len(shots)}')


def guard_summary(root, report):
    lines=read(report).splitlines()
    require(lines[0].endswith('/'+root.name) and lines[-1]=='PASS groups=21 requests=20 checked=5 response schemas'
            and sum(line.startswith('PASS ') for line in lines[:-1])==21, 'Incomplete GUI suite')
    modes=[line.split()[3] for line in lines if line.startswith('PASS Qt Test ')]
    require(len(modes)==len(set(modes))==15 and 'capture_guard' in modes, 'Missing Qt mode')
    for mode in modes:
        path=root / mode
        expected='layout' if mode[0].isdigit() else mode
        log=read(path/'ui.txt')
        require('PASS '+expected in log and 'FAIL' not in log,'Missing UI completion')
    require(not list((root/'capture_guard').rglob('*.png')), 'Unexpected login image')
    print('PASS guard run: 21 groups, 15 Qt modes including capture_guard, zero PNG for interrupted account input')


def workflow(log, folder):
    text = read(log)
    captures = re.findall(r'^CAPTURE (\w+) (\d+)x(\d+) dpi=',text,re.M)
    require(len(captures)==9 and text.count('PASS packaged client ')==2 and
            text.count('PASS client closed normally')==2 and 'FAIL' not in text and
            'PASS complete 17-step GUI scenario' in text, 'GUI workflow incomplete')
    for name,w,h in captures:
        png(folder / (name+'.png'),(int(w),int(h)))
    sequence = re.findall(r'active/returned/cancelled=([0-9/]+),',text)
    require(sequence==['2/2/0/0/0/0','2/1/1/1/0/0','2/2/0/0/1/0','2/1/1/1/1/0',
                       '2/2/0/0/1/1','2/2/0/0/1/1'], 'GUI stock/history delta')
    print('QA-D01/F02 UIA verified: 9 PNG, 6 SQL snapshots, 2 launches, terminal rows after restart')


def course(folder, backup, evidence, project, member=None):
    audit_file = evidence / 'report/report_audit.json'
    if member is None:
        audit = json.loads(subprocess.check_output(
            ['git','show',BASELINE+':docs/06_testing/evidence/r5/report/report_audit.json'],cwd=project))
    else:
        audit = json.loads(read(audit_file))
        check_delta(project,project/'delivery/named'/(GENERIC+'.zip'),folder,backup,member,
                    evidence/'qa/final/extract.txt')
    schema = json.loads(read(evidence / 'database/schema.json'))
    stem = folder / '图书管理系统设计及开发'
    for ext in ('docx','pdf'):
        require(hashlib.sha256(stem.with_suffix('.'+ext).read_bytes()).hexdigest()==audit[ext+'_sha256'].lower(),
                'Wrong report edition')
    with ZipFile(stem.with_suffix('.docx')) as doc:
        require(doc.testzip() is None, 'Word container')
        document = ET.fromstring(doc.read('word/document.xml'))
        photos = {hashlib.sha256(doc.read(n)).hexdigest() for n in doc.namelist() if n.startswith('word/media/')}
        originals = set(audit['screens_sha256'].values())
        require(len(originals)==13 and originals<=photos, 'Original screenshot correspondence')
    w = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
    tables = [[[ ''.join(x.text or '' for x in c.iter(w+'t')) for c in r.findall(w+'tc')]
               for r in table.findall(w+'tr')] for table in document.findall('./'+w+'body/'+w+'tbl')]
    require(len(tables)==21, 'Table count')
    if member is None:
        require('待补充' in tables[0][1][0], 'Changed authorship')
    names = ('BookCategories','Books','BookCopies','ReaderCategories','Readers','Accounts','Loans')
    verify = read(evidence / 'database/restore.txt')
    require('RESTORE DATABASE [LibrarySystem_RestoreValidation_R5] WITH MOVE, CHECKSUM, RECOVERY PASS' in verify
            and 'DBCC CHECKDB PASS' in verify, 'Missing actual restore log')
    digest = hashlib.sha256(backup.read_bytes()).hexdigest().upper()
    original = read(evidence / 'database/backup.txt')
    require(f'LibrarySystem.bak bytes={backup.stat().st_size} SHA256={digest}' in original
            and digest in verify and 'BackupType=1 FULL' in verify, 'Backup mismatch')
    print(f'Independent backup fingerprint bytes={backup.stat().st_size} SHA256={digest}')
    require(len(schema['columns'])==38, 'Unexpected table shape')
    for i,name in enumerate(names):
        columns = [field for field in schema['columns'] if field['table']==name]
        rows = tables[i+9][1:]
        require(len(rows)==len(columns)>0, 'Missing column')
        for row,field in zip(rows,columns):
            default = {'((0))':'0','((1))':'1',"('BORROWED')":"'BORROWED'",
                       '(sysutcdatetime())':'SYSUTCDATETIME()',None:'无'}[field['default']]
            if field['identity']:
                default = '自增'
            if field['sqlType']=='rowversion':
                default = '系统生成'
            require(row[:4]==[field['column'],field['sqlType'],'是' if field['nullable'] else '否',default],
                    f'Column mismatch in {name}')
        total = next(int(row[2]) for row in tables[19] if row[0]==name)
        require(total>=3 and f'{name}={total} ' in verify and f'Source/restored comparison PASS {name}' in verify,
                f'Table totals for {name}')
    with pymupdf.open(stem.with_suffix('.pdf')) as pdf:
        pages = [re.sub(r'\s+','',p.get_text()) for p in pdf]
        require(len(pages)==30 and all(pages) and all(p.get_pixmap(matrix=pymupdf.Matrix(.35,.35)).samples
                                                     for p in pdf), 'PDF rendering failed')
        chapters = {3:'分组说明',4:'系统功能设计',14:'数据库需求分析',17:'数据库概念结构设计',
                    20:'数据库逻辑结构设计',23:'数据库物理结构设计'}
        require(all(label in pages[n-1] and label in pages[1] for n,label in chapters.items()),'TOC chapters')
        if member is None:
            require([i+1 for i,p in enumerate(pages) if '待补充' in p]==[1,3], 'Version changed, re-review placeholders')
        else:
            paragraphs = [''.join(x.text or '' for x in p.iter(w+'t'))
                          for p in document.findall('./'+w+'body/'+w+'p')]
            check_report(member,paragraphs,tables,pages)
            test_member_guards(member,paragraphs,tables,pages)
    if member is None:
        print('E2E-03 PARTIAL: DOCX and PDF SHA match, 30 pages render, 6 chapters, 13 originals, 38 columns; members pending')
        print('E2E-04 PARTIAL: restore log, DBCC, 7 tables and report counts agree; final archive checked separately')
    else:
        print('E2E-03 PASS: DOCX/PDF fingerprints, cover, single member, duties, rank, no placeholders, 30 pages, 6 chapters, 13 originals, 38 columns')
        print('E2E-04 PARTIAL: backup, restore, DBCC, data, named ZIP and Windows workflow verified; RAR pending')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--member-file',type=Path)
    for name in ['project','api','layouts','workflow_log','workflow_images','report','backup']:
        parser.add_argument('--'+name.replace('_','-'), type=Path, required=True)
    args = parser.parse_args()
    evidence = args.project / 'docs/06_testing/evidence/r5'
    history(args.project,evidence)
    if args.member_file:
        guard_summary(args.layouts,args.project/'build/verification/r5/guard_gui_final.txt')
        require('target=LibrarySystem_R5_QA_Named ' in read(args.api) and
                'DB=LibrarySystem_R5_QA_Named,' in read(args.workflow_log),
                'Expected fresh GUI and API logs from named restore')
    api(args.project,args.api)
    layouts(args.layouts)
    workflow(args.workflow_log,args.workflow_images)
    member = load_member(args.member_file) if args.member_file else None
    course(args.report,args.backup,evidence,args.project,member)
