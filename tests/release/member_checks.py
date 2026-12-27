"""Checks for the owner-supplied edition. No personal fields or named paths in errors or logs."""
from copy import deepcopy
from hashlib import sha256
import json
import re
import subprocess
from zipfile import ZipFile

BASELINE = 'c9be8d72ef49c05cde385df9206eddc58371bc5f'
NAMED_BASELINE = 'e8edf55f2fe26f214fa16db9bbdfc20078289738'
GENERIC = 'LibrarySystem_R5_Candidate'
TITLE = '01_设计文档/图书管理系统设计及开发'
DRIVER = '03_程序/项目源代码/tests/gui_driver.cpp'
FIELDS = ('class_name','name','student_id','date')


def require(condition, label):
    if not condition:
        raise AssertionError(label)


def load_member(private_file):
    try:
        data = json.loads(private_file.read_text(encoding='utf-8-sig'))
        require(set(data)==set(FIELDS), 'Private file schema')
        require(all(isinstance(v,str) and v and v==v.strip() and
                    not re.search(r'[<>"\\/:|?*\x00-\x1f]',v) for v in data.values()),'Private fields')
        require(data['student_id'].isdigit(), 'Student identifier type')
        return data
    except Exception:
        raise AssertionError('Cannot verify private member input') from None


def confirm_alias(archive, member):
    """Never include an interpolated archive path in a diagnostic."""
    try:
        require(archive.name==GENERIC+'.zip','Generic archive')
        filename = '_'.join([member['class_name'],member['student_id'],member['name'],'组.zip'])
        alias = archive.with_name(filename)
        require(alias.is_file() and not alias.is_symlink() and alias.read_bytes()==archive.read_bytes(),
                'Outer archive')
    except Exception:
        raise AssertionError('Missing or incorrect course archive name or bytes') from None


def compact(text):
    return re.sub(r'\s+', '',text)


def check_report(member, paragraphs, tables, pdf_pages):
    require(len(tables[0])==2 and len(tables[0][1])==4, 'Exactly one member row required')
    require([compact(c) for c in tables[0][0]]==['姓名','学号','主要任务及负责成果','贡献排名'],
            'Member table labels')
    person,identifier,work,rank = map(compact,tables[0][1])
    require(person==compact(member['name']) and identifier==member['student_id'], 'Member table identity')
    require(rank=='第1名', 'Single-member contribution rank')
    require(work=='课程需求分析与系统设计、数据库建模与实现、客户端和服务端开发、测试与报告撰写',
            'Incomplete responsibilities')
    body = compact(''.join(paragraphs)+''.join(cell for tab in tables for row in tab for cell in row))
    pdf = list(map(compact,pdf_pages))
    for word in ('待补','待负责人','按实际分工补充','表中占位行不代表小组人数','待填写'):
        require(word not in body and not any(word in page for page in pdf),'Unresolved placeholder')
    cover = compact(''.join(paragraphs)).split('目录',1)[0]
    for page in (cover,pdf[0]):
        require('班级'+compact(member['class_name']) in page and '小组成员'+person in page
                and '学号'+identifier in page and compact(member['date']) in page,'Cover fields')
    require(person in pdf[2] and identifier in pdf[2] and work in pdf[2] and rank in pdf[2] and
            compact(member['class_name']) in pdf[2] and '贡献排名' in pdf[2],
            'PDF member row or assignment')
    require(all(person not in page and identifier not in page and compact(member['class_name']) not in page
                for n,page in enumerate(pdf) if n not in (0,2)), 'Identity outside cover or group page')


def test_member_guards(member, paragraphs, tables, pages):
    # Mutate in memory so the checked documents and local profile remain unchanged.
    def must_fail(data=member, text=paragraphs, grid=tables, pdf=pages):
        try:
            check_report(data,text,grid,pdf)
        except AssertionError:
            return
        raise AssertionError('Member report mutation was not rejected')

    for field in FIELDS:
        must_fail(data={**member,field:'[missing]'})
    for index in range(4):
        grid = deepcopy(tables)
        grid[0][1][index] = '[invalid]'
        must_fail(grid=grid)
    must_fail(grid=[tables[0][:1]]+tables[1:])
    must_fail(grid=[tables[0]+[tables[0][1]]]+tables[1:])
    must_fail(text=paragraphs+['〔待补充〕'])
    for index in (0,2,15):
        pdf = pages.copy()
        pdf[index] = '〔待补充〕' if index==15 else '[missing]'
        must_fail(pdf=pdf)
    pdf = pages.copy()
    pdf[20] += member['student_id']
    must_fail(pdf=pdf)
    print('PASS 15 in-memory counterexamples: private fields, member cells and row count, placeholders, cover and unexpected identity')


def check_delta(project, archive, folder, backup, member, frozen_log):
    """Independently compare every decompressed payload with the frozen first edition."""
    confirm_alias(archive,member)
    old = project/'delivery'/(GENERIC+'.zip')
    approved = frozen_log.read_text('utf-8-sig').split()[2]
    require(sha256(old.read_bytes()).hexdigest()==approved, 'Changed first archive')
    def contents(path):
        with ZipFile(path) as package:
            require(package.testzip() is None, 'Archive CRC')
            prefix = GENERIC+'/'
            names = package.namelist()
            require(len(names)==len(set(names))==198 and all(n.startswith(prefix) for n in names),
                    'Archive root or count')
            return {n[len(prefix):]:sha256(package.read(n)).hexdigest() for n in names}
    first, latest = contents(old),contents(archive)
    changed = {TITLE+'.docx',TITLE+'.pdf',DRIVER,'SHA256SUMS.txt'}
    require(first.keys()==latest.keys() and {k for k in first if first[k]!=latest[k]}==changed,
            'Unexpected candidate delta')
    for ext in ('docx','pdf'):
        require(sha256((folder/('图书管理系统设计及开发.'+ext)).read_bytes()).hexdigest()==latest[TITLE+'.'+ext],
                'Different extracted document')
    require(sha256(backup.read_bytes()).hexdigest()==latest['02_数据库备份/LibrarySystem.bak'],
            'Different extracted backup')
    with ZipFile(archive) as new:
        payload = new.read(GENERIC+'/'+DRIVER).replace(b'\r\n',b'\n')
        committed = subprocess.check_output(['git','show',NAMED_BASELINE+':tests/gui_driver.cpp'],cwd=project)
        require(payload==committed.replace(b'\r\n',b'\n'),'Unexpected GUI driver revision')
    print('PASS outer name and archive bytes, exact archive delta: 194 unchanged payloads, 2 reports, committed GUI test driver and manifest')
