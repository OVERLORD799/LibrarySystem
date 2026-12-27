"""Read-only contract, traceability and optional SQL Server metadata verification."""
import argparse
import collections
import re
import subprocess
import xml.etree.ElementTree as ET
from urllib.parse import unquote, urlsplit

from stage import ROOT, MANIFEST, CURRENT, Baseline

DOCS = ROOT / 'docs'
DB = DOCS / '03_database'
REQ = DOCS / '01_requirements'
TEST = DOCS / '06_testing'
ID = r'(?:FR|BR|NFR|CR)-\d{3}'
CASE = r'(?:BUILD|UNIT|ODBC|CFG|HTTP|DB|API|DOC|GIT|UT|IT|UI|E2E)-\d{2,3}'


def rows(body, first):
    return [line[2:-2].split(' | ') for line in body.splitlines()
            if re.match(r'^\| ' + first + r' \|', line)]


def check_docs(base):
    documents = base.documents()
    links = 0
    for file in documents:
        source = re.sub(r'^' + chr(96) * 3 + r'.*?^' + chr(96) * 3, '',
                        base.read(file), flags=re.S | re.M)
        for raw in re.findall(r'\[[^\]\n]*\]\(([^)\n]+)\)', source):
            target = urlsplit(raw)
            if target.scheme in ('http', 'https'):
                continue
            path = (file.parent / unquote(target.path)).resolve() if target.path else file
            assert path.is_relative_to(ROOT) and base.exists(path), (file, raw)
            if target.fragment:
                anchors = {re.sub(r'[^\w\- ]', '', s.lower()).replace(' ', '-')
                           for s in re.findall(r'^#+ (.+)$', base.read(path), re.M)}
                assert unquote(target.fragment) in anchors, (file, raw)
            links += 1
    requirements = base.read(REQ / 'requirements.md')
    matrix = base.read(REQ / 'traceability_matrix.md')
    keys = [a or b for a, b in re.findall(
        r'^(?:#### (FR-\d{3}) |\| ((?:NFR|BR|CR)-\d{3}) \|)', requirements, re.M)]
    entries = rows(matrix, ID)
    assert len(keys) == len(set(keys)) and set(keys) == base.expected_ids()
    assert keys == [row[0] for row in entries] and all(len(row) == 6 for row in entries)
    if base.name == 'R1':
        report = base.read(TEST / 'round1_verification.md')
        for test in set(re.findall(r'\b(?:BUILD|HTTP|DB|ODBC|CFG|UNIT|API|DOC)-\d{2}\b', matrix)):
            assert test in report, test
    else:
        cases = rows(base.read(TEST / 'test_cases.md'), CASE)
        assert cases and len(cases) == len({row[0] for row in cases})
        forward, reverse = set(), set()
        for entry in entries:
            tests = entry[4].split('、')
            assert all(re.fullmatch(CASE, c) for c in tests) and len(tests) == len(set(tests)), (entry[0], tests)
            if base.name == 'R2-A' and entry[0].startswith('FR-'):
                assert '未实现' in entry[-1], entry
            forward.update((entry[0], case) for case in tests)
        for row in cases:
            assert len(row) == (12 if base.name in ('R4', 'R5') else 9) and all(row), row
            if base.name in ('R4', 'R5'):
                assert re.fullmatch(r'(?:\[[^\]]+\]\([^)]+\)\s*)+', row[-2]), row
                if row[-1] == 'PASS':
                    assert '(evidence/swarm/' in row[-2], row
            assert row[-1] in {'PASS', 'FAIL', 'PLANNED', 'BLOCKED', 'NOT RUN', 'PARTIAL'}, row
            reverse.update((req, row[0]) for req in row[1].split('、'))
        assert forward == reverse, forward ^ reverse
        decisions = rows(base.read(DOCS / '02_architecture/design_decisions.md'), r'P[012]-\d{2}')
        approved = {row[0] for row in decisions}
        expected = {f'P1-{i:02d}' for i in range(1, 11)} | {'P0-01','P0-02','P0-03','P0-05','P0-17','P0-18'}
        if base.name in ('R2-B', 'R4', 'R5'):
            expected.update(f'P2-{i:02d}' for i in range(1, 7))
            prior = rows(Baseline('R2-A' if base.name == 'R2-B' else 'R2-B').read(TEST / 'test_cases.md'), CASE)
            old_links = {(req, row[0]) for row in prior for req in row[1].split('、')}
            assert old_links <= forward, old_links - forward
            if base.name in ('R4', 'R5'):
                assert {r[0] for r in prior} <= {r[0] for r in cases}
                assert len(cases) >= 80 and len(forward) >= 261
            for key, *rest in entries:
                if key in ('FR-001','FR-007','FR-008'):
                    assert rest[-1].startswith('已实现'), key
                if base.name == 'R2-B' and key in {f'FR-{i:03d}' for i in range(2, 7)}:
                    assert '未实现' in rest[-1], key
                if base.name in ('R4', 'R5') and key in {f'FR-{i:03d}' for i in range(2, 7)}:
                    assert rest[-1].startswith('已实现'), key
        assert expected == approved and len(approved) == len(decisions), expected ^ approved
        for i in range(1, 11):
            decision_id = f'P1-{i:02d}'
            requirement_id = f'BR-{i+3:03d}' if i < 10 else 'NFR-006'
            record = next(r for r in decisions if r[0] == decision_id)
            assert requirement_id in record[7], decision_id
            assert re.search(r'^\| ' + requirement_id + r' \| ' + decision_id + '，', requirements, re.M)
            assert any(r[0] == requirement_id and decision_id in r[1] for r in entries)
        for decision in decisions:
            assert len(decision) == 11 and decision[2] == 'ACCEPTED' and all(decision), decision
            assert set(re.findall(ID, decision[7])) and set(re.findall(ID, decision[7])) <= set(keys)
            assert set(re.findall(CASE, decision[-1])) and set(re.findall(CASE, decision[-1])) <= {c[0] for c in cases}
        print('Decisions:', len(decisions), 'P1=10. Trace links:', len(forward),
              'cases:', dict(collections.Counter(c[-1] for c in cases)))
    draw = ET.fromstring(base.read(DOCS / '02_architecture/library_layers.drawio'))
    pages = draw.findall('diagram')
    assert len(pages) == 3
    for page in pages:
        cells = page.findall('.//mxCell')
        identifiers = {c.get('id') for c in cells}
        assert len(cells) == len(identifiers)
        for cell in cells:
            assert all(cell.get(k) in identifiers for k in ('source','target','parent') if k in cell.attrib)
    print(f'DOC-01: {len(documents)} Markdown files, {links} local links/images, '
          f'{len(keys)} unique requirements, {len(pages)} draw.io pages (XML/references)')


def dictionary(base):
    result = {}
    for section in re.split(r'^## \d+\. ', base.read(DB / 'data_dictionary.md'), flags=re.M)[1:]:
        name = section.split(' ', 1)[0]
        if name == 'BookInventory':
            continue
        for column, sql_type, nullable in re.findall(
                r'^\| (\w+) \| ([a-z0-9()]+) \| (是|否) \|', section, re.M):
            key = name, column
            assert key not in result, key
            result[key] = (sql_type, int(nullable == '是'))
    return result


def check_entities(base, fields):
    source = base.read(DB / 'er_diagram.mmd')
    ddl = base.read('database/scripts/01_schema.sql')
    diagram, declared, links = {}, {}, set()
    for name, lines in re.findall(r'^    (\w+)\[.*?\] \{\n(.*?)^    \}', source, re.S | re.M):
        for dtype, column in re.findall(r'^        (\w+) (\w+)', lines, re.M):
            assert (name, column) not in diagram
            diagram[name, column] = dtype
    for name, lines in re.findall(r'CREATE TABLE dbo\.(\w+) \(\n(.*?)^    \);', ddl, re.S | re.M):
        for col, dtype, null in re.findall(
                r'^        (\w+) ([a-z0-9()]+)(?: IDENTITY\(1,1\)| COLLATE \w+)? (NOT NULL|NULL)\b', lines, re.M):
            declared[name, col] = dtype, int(null == 'NULL')
        for col, parent, key in re.findall(r'FOREIGN KEY \((\w+)\)\s+REFERENCES dbo\.(\w+)\((\w+)\) ON DELETE NO ACTION',lines):
            links.add(f'{name}.{col}>{parent}.{key}')
    if base.name in ('R2-B', 'R4', 'R5'):
        upgrade = base.read('database/scripts/05_auth_environment.sql')
        added = re.findall(r'ALTER TABLE dbo\.(\w+) ADD (\w+) (\w+) (NOT NULL|NULL);', upgrade)
        assert added == [('Accounts', 'AccountVersion', 'rowversion', 'NOT NULL')]
        for table, col, dtype, null in added:
            declared[table, col] = dtype, int(null == 'NULL')
    assert declared == fields, declared.items() ^ fields.items()
    assert diagram == {k: v[0].split('(')[0] for k,v in fields.items()}, 'ER/dictionary mismatch'
    relations = re.findall(r'^    (\w+) ([|o]{2}\.\.[o|{]+) (\w+) :', source, re.M)
    assert links == set(base.expected.get('references', MANIFEST['references'])), links
    expected = {(x.split('>')[1].split('.')[0], x.split('.')[0]) for x in links}
    assert len(relations) == len(expected) and {(p,c) for p,_,c in relations} == expected
    for parent, card, child in relations:
        assert card == (('|o..o|' if base.name == 'R1' else '|o..||') if child == 'Accounts' else '||..o{')
    assert len(fields) == base.expected['columns'] and set(base.expected['seed']) == {t for t,_ in fields}
    print('DDL / ER / dictionary:',len(fields),'columns,',len(links),'NO ACTION relationships')
    return links

def delivery_database(database):
    return re.fullmatch(r'LibrarySystem(?:_(?:RestoreValidation_R5|R5_(?:QA|Package|Screenshots))(?:_[A-Za-z0-9]{1,24})?)?', database)


def database_reader(database):
    if not delivery_database(database) and not re.fullmatch(r'LibrarySystem_(Dev|Test_[a-zA-Z0-9_]{1,64})', database):
        raise ValueError('Expected a recognized local database for read-only checks')
    def query(sql):
        result = subprocess.check_output(['sqlcmd','-S',r'.\SQLEXPRESS','-E','-C','-l','5',
            '-b','-d',database,'-h','-1','-W','-w','65535','-s','|','-Q','SET NOCOUNT ON; '+sql])
        return [line.strip().split('|') for line in result.decode('ascii').splitlines() if line.strip()]
    return query


def compare_databases(first, second):
    """Check both install paths down to definitions, including index key order and included columns."""
    assert first.casefold() != second.casefold(), 'Compare two distinct databases'
    readers = [database_reader(db) for db in (first, second)]
    checks = {
        'columns': """SELECT t.name,c.column_id,c.name,TYPE_NAME(c.user_type_id),c.max_length,
            c.precision,c.scale,c.is_nullable,c.is_identity,ISNULL(c.collation_name,'-')
            FROM sys.tables t JOIN sys.columns c ON t.object_id=c.object_id""",
        'constraints': """SELECT OBJECT_NAME(parent_object_id),name,definition
            FROM sys.check_constraints UNION ALL
            SELECT OBJECT_NAME(parent_object_id),name,definition FROM sys.default_constraints""",
        'index parts': """SELECT t.name,i.name,i.type_desc,i.is_unique,i.is_primary_key,i.is_unique_constraint,
            ISNULL(i.filter_definition,'-'),k.index_column_id,k.key_ordinal,k.is_descending_key,
            k.is_included_column,COL_NAME(t.object_id,k.column_id)
            FROM sys.tables t JOIN sys.indexes i ON i.object_id=t.object_id
            JOIN sys.index_columns k ON i.object_id=k.object_id AND i.index_id=k.index_id""",
        'foreign keys': """SELECT f.name,OBJECT_NAME(k.parent_object_id),
            COL_NAME(k.parent_object_id,k.parent_column_id),OBJECT_NAME(k.referenced_object_id),
            COL_NAME(k.referenced_object_id,k.referenced_column_id),f.delete_referential_action_desc,
            f.update_referential_action_desc,f.is_disabled,f.is_not_trusted
            FROM sys.foreign_keys f JOIN sys.foreign_key_columns k ON f.object_id=k.constraint_object_id""",
        'modules': """SELECT OBJECT_NAME(object_id),uses_ansi_nulls,uses_quoted_identifier,
            CONVERT(varchar(64),HASHBYTES('SHA2_256',REPLACE(definition,CHAR(13),'')),2)
            FROM sys.sql_modules WHERE OBJECTPROPERTY(object_id,'IsMSShipped')=0""",
    }
    totals = {}
    for label, sql in checks.items():
        a, b = (sorted(read(sql)) for read in readers)
        assert a and a == b, (label, [v for v in a if v not in b], [v for v in b if v not in a])
        totals[label] = len(a)
    print('DB-12: the two databases have matching definitions:', totals)


def check_business_rows(query, seed):
    """Read-only after the suites. Preserve the initial ID ranges while allowing additional test records."""
    ids = {'BookCategories': 'BookCategoryID', 'ReaderCategories': 'ReaderCategoryID',
           'Books': 'BookID', 'Readers': 'ReaderID', 'Accounts': 'AccountID',
           'BookCopies': 'CopyID', 'Loans': 'LoanID'}
    assert ids.keys() == seed.keys()
    counts = query(" UNION ALL ".join(
        f"SELECT '{table}',COUNT_BIG(*),SUM(CASE WHEN {key} BETWEEN 1 AND {seed[table]} THEN 1 ELSE 0 END)"
        f" FROM dbo.[{table}]" for table, key in ids.items()))
    assert {table: int(n) for table, _, n in counts} == seed, counts
    print('Original ID ranges intact:', seed)
    print('Current rows:', {table: int(total) for table, total, _ in counts})
    # Check the individual bindings. Equal totals would miss swapped active and inactive samples.
    accounts = query("""SELECT AccountID,RoleCode,COALESCE(ReaderID,0),IsEnabled,
        CASE WHEN PasswordHash IS NULL THEN 0 ELSE 1 END
        FROM dbo.Accounts WHERE AccountID BETWEEN 1 AND 5 ORDER BY AccountID""")
    assert accounts == [['1', 'ADMIN', '0', '1', '1'],
                        ['2', 'READER', '1', '1', '1'],
                        ['3', 'READER', '2', '1', '1'],
                        ['4', 'READER', '3', '0', '0'],
                        ['5', 'READER', '4', '0', '0']], accounts
    assert query("""SELECT COUNT(*) FROM dbo.Readers r FULL JOIN
        (SELECT ReaderID,LoginName FROM dbo.Accounts WHERE RoleCode='READER') a ON a.ReaderID=r.ReaderID
        WHERE r.ReaderID IS NULL OR a.ReaderID IS NULL OR
        CONVERT(varbinary(128),a.LoginName)<>CONVERT(varbinary(128),r.ReaderNumber)""") == [['0']]
    assert query("""SELECT COUNT(*) FROM dbo.Loans WHERE LoanID BETWEEN 1 AND 8 AND LoanStatus<>
        CASE WHEN LoanID=2 THEN 'CANCELLED' WHEN LoanID IN(1,3) THEN 'RETURNED' ELSE 'BORROWED' END""") == [['0']]
    assert query("""SELECT COUNT_BIG(*) FROM dbo.Loans WHERE DueAt<>DATEADD(day,BorrowPeriodDaysSnapshot,BorrowedAt)
        OR (LoanStatus='CANCELLED' AND CancelledAt>DATEADD(millisecond,600000,BorrowedAt))""") == [['0']]
    assert query("""SELECT COUNT_BIG(*) FROM dbo.BookCopies c OUTER APPLY
        (SELECT COUNT(*) AS n FROM dbo.Loans l WHERE c.CopyID=l.CopyID AND l.LoanStatus='BORROWED') active
        WHERE active.n<>CONVERT(int,c.IsBorrowed)""") == [['0']]
    assert query("""SELECT COUNT_BIG(*) FROM dbo.Books b LEFT JOIN dbo.BookInventory i ON i.BookID=b.BookID
        WHERE i.BookID IS NULL OR i.TotalCopies<>(SELECT COUNT(*) FROM dbo.BookCopies WHERE BookID=b.BookID)
        OR i.AvailableCopies<>(SELECT COUNT(*) FROM dbo.BookCopies WHERE BookID=b.BookID AND IsBorrowed=0)
        """) == [['0']]
    status = dict(query("SELECT LoanStatus,COUNT_BIG(*) FROM dbo.Loans GROUP BY LoanStatus"))
    stocked = query("SELECT SUM(TotalCopies),SUM(AvailableCopies) FROM dbo.BookInventory")[0]
    assert int(status['BORROWED']) == int(stocked[0])-int(stocked[1])
    print('Loan states:', status, 'Stock total/available:', '/'.join(stocked))
    print('PASS seed roles and states, matched accounts, terms, deadlines, occupancy and inventory')


def check_database(base, database, fields, links, fixture):
    if delivery_database(database):
        assert base.name == 'R5' and fixture in (None, 'delivery')
    elif fixture == 'delivery':
        raise ValueError('Delivery checks need an installation or a restored course backup')
    query = database_reader(database)
    metadata = query("""
        SELECT t.name,c.name,ty.name +
            CASE WHEN ty.name='nvarchar' THEN CONCAT('(',c.max_length/2,')')
                 WHEN ty.name='varchar' THEN CONCAT('(',c.max_length,')')
                 WHEN ty.name='datetime2' THEN CONCAT('(',c.scale,')') ELSE '' END,
            CONVERT(int,c.is_nullable)
        FROM sys.tables t JOIN sys.columns c ON t.object_id=c.object_id
        JOIN sys.types ty ON ty.user_type_id=c.user_type_id WHERE t.schema_id=SCHEMA_ID('dbo');
    """)
    sql_fields = {(t,c):("rowversion" if ty == "timestamp" else ty,int(n)) for t,c,ty,n in metadata}
    assert sql_fields == fields, sql_fields.items() ^ fields.items()
    fk = query("""
        SELECT CONCAT(OBJECT_NAME(k.parent_object_id),'.',COL_NAME(k.parent_object_id,k.parent_column_id),
            '>',OBJECT_NAME(k.referenced_object_id),'.',COL_NAME(k.referenced_object_id,k.referenced_column_id)),
            f.delete_referential_action_desc,f.is_disabled,f.is_not_trusted
        FROM sys.foreign_key_columns k JOIN sys.foreign_keys f ON f.object_id=k.constraint_object_id;
    """)
    assert len(fk) == len(links) and {row[0] for row in fk} == links
    assert all(row[1:] == ['NO_ACTION','0','0'] for row in fk)
    objects = query("""SELECT type,COUNT(*) FROM sys.objects WHERE is_ms_shipped=0 GROUP BY type""")
    actual = {k.strip():int(n) for k,n in objects}
    wanted = base.expected
    ddl = base.read('database/scripts/01_schema.sql')
    assert actual['U'] == actual['PK'] == len(wanted['seed']) and actual['F']==len(links)
    assert actual['C']==wanted['checks'] and actual['V']==1
    assert actual['UQ']==len(re.findall(r'CONSTRAINT UQ_',ddl))
    assert query("SELECT COUNT(*) FROM sys.check_constraints WHERE is_disabled=1 OR is_not_trusted=1")==[['0']]
    assert query("SELECT CONVERT(nvarchar(32),value) FROM sys.extended_properties WHERE class=0 AND name='LibrarySystemSchema'")==[[wanted['schema']]]
    assert query("SELECT name FROM sys.views WHERE is_ms_shipped=0")==[['BookInventory']]
    assert query("SELECT name FROM sys.triggers WHERE is_disabled=0")==[[n] for n in wanted['checkTriggers']]
    indexes = query("""SELECT i.name, i.is_unique,ISNULL(i.filter_definition,'-'),
        STRING_AGG(COL_NAME(i.object_id,k.column_id),',') WITHIN GROUP (ORDER BY k.key_ordinal)
        FROM sys.indexes i JOIN sys.tables t ON i.object_id=t.object_id
        JOIN sys.index_columns k ON i.object_id=k.object_id AND i.index_id=k.index_id
        WHERE k.key_ordinal>0 AND i.is_disabled=0 GROUP BY i.name,i.is_unique,i.filter_definition;""")
    names=set(re.findall(r'(?:CONSTRAINT |INDEX )((?:IX|UX|PK|UQ)_\w+)',ddl))
    assert len(indexes)==wanted['indexes'] and {row[0] for row in indexes} == names
    filtered={'UX_Books_ISBN':('1','[ISBN] IS NOT NULL','ISBN'),
              'UX_Accounts_Reader':('1','[ReaderID] IS NOT NULL','ReaderID'),
              'UX_Loans_ActiveCopy':('1',"[LoanStatus]='BORROWED'",'CopyID')}
    if base.name!='R1':
        filtered['IX_Loans_ActiveReader']=('0',"[LoanStatus]='BORROWED'",'ReaderID')
    assert {name:(uq,f.strip('()'),cols) for name,uq,f,cols in indexes if f!='-'}==filtered
    print('DB-12:',database,'metadata',actual,'indexes',len(indexes),'filtered',len(filtered))
    if delivery_database(database):
        assert query("SELECT CONVERT(nvarchar(32),value) FROM sys.extended_properties WHERE class=0 AND name='LibrarySystemRelease'") == [[wanted['deliveryMarker']]]
        assert query("SELECT COUNT(*) FROM sys.extended_properties WHERE class=0 AND name='LibrarySystemFixture'") == [['0']]
        assert query("SELECT COUNT(*) FROM dbo.Accounts WHERE DATALENGTH(AccountVersion)<>8") == [['0']]
        if fixture == 'delivery':
            counts = {k:int(n) for k,n in query(' UNION ALL '.join(
                f"SELECT '{table}',COUNT(*) FROM dbo.[{table}]" for table in wanted['seed']))}
            assert counts == wanted['deliveryRows'] and min(counts.values()) >= 3, counts
            assert dict(query("SELECT LoanStatus,COUNT(*) FROM dbo.Loans GROUP BY LoanStatus")) == {
                'BORROWED':'6', 'RETURNED':'5', 'CANCELLED':'2'}
            assert query("""SELECT COUNT(*) FROM dbo.BookCopies c WHERE CONVERT(int,c.IsBorrowed)<>
                (SELECT COUNT(*) FROM dbo.Loans l WHERE l.CopyID=c.CopyID AND l.LoanStatus='BORROWED')""") == [['0']]
            assert query("""SELECT COUNT(*) FROM dbo.Readers r FULL JOIN
                (SELECT LoginName, ReaderID FROM dbo.Accounts WHERE RoleCode='READER') a ON r.ReaderID=a.ReaderID
                WHERE r.ReaderID IS NULL OR a.ReaderID IS NULL OR
                    CONVERT(varbinary(128),a.LoginName)<>CONVERT(varbinary(128),r.ReaderNumber)""") == [['0']]
            print('Course data:', counts, 'matched all reader accounts and physical copy states')
        return
    if base.name in ('R2-B', 'R4', 'R5'):
        environments = {'LibrarySystem_Dev': wanted['devFixture'], 'LibrarySystem_Test_Integration': wanted['fixture']}
        if base.name in ('R4', 'R5'):
            environments.update(wanted['businessFixtures'])
        if base.name == 'R5':
            environments['LibrarySystem_Test_R5_Activation'] = wanted['activationFixture']
        assert database in environments
        marker = environments[database]
        assert query("SELECT CONVERT(nvarchar(32),value) FROM sys.extended_properties WHERE class=0 AND name='LibrarySystemFixture'")==[[marker]]
        assert query("SELECT COUNT(*) FROM dbo.Accounts WHERE DATALENGTH(AccountVersion)<>8")==[['0']]
    if fixture == 'business':
        assert base.name in ('R4', 'R5') and database in wanted['businessFixtures']
        check_business_rows(query, wanted['seed'])
        return
    if fixture:
        seed = MANIFEST['stages']['R1']['seed'] if fixture == 'migration' else wanted['seed']
        counts = {k:int(n) for k,n in query(' UNION ALL '.join(
            f"SELECT '{table}',COUNT(*) FROM dbo.[{table}]" for table in seed))}
        assert min(counts.values())>=3
        for table,n in seed.items():
            if fixture=='after' and table=='Loans':
                assert counts[table] >= n + 2 and (counts[table]-n)%2 == 0
                assert query(f"SELECT COUNT(*) FROM dbo.Loans WHERE LoanID>{n} AND LoanStatus<>'RETURNED'")==[['0']]
            else:
                assert counts[table]==n,(table,n,counts[table])
        if base.name in ('R1', 'R2-A'):
            assert query("SELECT COUNT(*) FROM dbo.Accounts WHERE IsEnabled<>0 OR PasswordHash IS NOT NULL")==[['0']]
            print('Disabled accounts without credentials:', counts['Accounts'])
        if base.name in ('R2-B', 'R4', 'R5'):
            assert fixture == 'auth'
            assert query("""SELECT SUM(CONVERT(int,IsEnabled)),COUNT(PasswordHash),
                SUM(CASE WHEN RoleCode='ADMIN' AND ReaderID IS NULL AND IsEnabled=1 THEN 1 ELSE 0 END)
                FROM dbo.Accounts""")==[[str(wanted['enabled']),str(wanted['enabled']),'1']]
            assert query("""SELECT COUNT(*) FROM dbo.Accounts a JOIN dbo.Readers r ON r.ReaderID=a.ReaderID
                         WHERE CONVERT(varbinary(128),a.LoginName)<>CONVERT(varbinary(128),r.ReaderNumber)""")==[['0']]
        print('Fixture',fixture,counts,'total',sum(counts.values()))


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run without -O to enable assertions')
    parser = argparse.ArgumentParser()
    parser.add_argument('--database')
    parser.add_argument('--compare-database', help='Second isolated DB for installation/upgrade parity')
    parser.add_argument('--fixture',choices=['seed','after','migration','auth','business','delivery'])
    parser.add_argument('--stage',default=CURRENT,choices=MANIFEST['stages'])
    args=parser.parse_args()
    if (args.fixture or args.compare_database) and not args.database:
        parser.error('--fixture and --compare-database require --database')
    base=Baseline(args.stage)
    fields=dictionary(base)
    edges=check_entities(base,fields)
    if args.database:
        check_database(base,args.database,fields,edges,args.fixture)
    if args.compare_database:
        second_fixture = args.fixture if base.name in ('R2-B', 'R4', 'R5') else None
        if second_fixture == 'business' and args.compare_database not in base.expected['businessFixtures']:
            second_fixture = None  # Dev and Integration have their own exact-count auth verification.
        check_database(base, args.compare_database, fields, edges, second_fixture)
        compare_databases(args.database, args.compare_database)
    check_docs(base)
