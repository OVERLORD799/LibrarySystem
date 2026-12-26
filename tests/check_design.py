"""Round 1 read-only consistency checks. Python standard library, optional local sqlcmd."""
import argparse
import re
import subprocess
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / 'docs'
DB = DOCS / '03_database'


def text(file):
    return file.read_text(encoding='utf-8-sig')


def check_docs():
    documents = [ROOT / 'README.md', ROOT / 'AGENTS.md', *DOCS.rglob('*.md')]
    links = 0
    for file in documents:
        source = re.sub(r'^' + chr(96) * 3 + r'.*?^' + chr(96) * 3, '',
                        text(file), flags=re.S | re.M)
        for raw in re.findall(r'\[[^\]\n]*\]\(([^)\n]+)\)', source):
            target = urlsplit(raw)
            if target.scheme in ('http', 'https'):
                continue
            path = (file.parent / unquote(target.path)).resolve()
            assert path.is_relative_to(ROOT) and path.exists(), (file, raw)
            links += 1
    requirements = text(DOCS / '01_requirements/requirements.md')
    matrix = text(DOCS / '01_requirements/traceability_matrix.md')
    defined = re.findall(r'^(?:#### (FR-\d{3}) |\| ((?:NFR|BR|CR)-\d{3}) \|)', requirements, re.M)
    keys = [a or b for a, b in defined]
    rows = re.findall(r'^\| ([A-Z]+-\d{3}) \|', matrix, re.M)
    assert len(keys) == len(set(keys)) and keys == rows, (keys, rows)
    assert len(rows) == 21, rows
    report = text(DOCS / '06_testing/round1_verification.md')
    for test in set(re.findall(r'\b(?:BUILD|HTTP|DB|ODBC|CFG|UNIT|API|DOC)-\d{2}\b', matrix)):
        assert test in report, test
    print(f'DOC-01: {len(documents)} Markdown documents, {links} local links/images, {len(rows)} unique requirement rows')


def dictionary():
    result = {}
    for section in re.split(r'^## \d+\. ', text(DB / 'data_dictionary.md'), flags=re.M)[1:]:
        name = section.split(' ', 1)[0]
        if name == 'BookInventory':
            continue
        for column, sql_type, nullable in re.findall(
                r'^\| (\w+) \| ([a-z0-9()]+) \| (是|否) \|', section, re.M):
            key = name, column
            assert key not in result, key
            result[key] = (sql_type, int(nullable == '是'))
    return result


def check_entities(fields):
    source = text(DB / 'er_diagram.mmd')
    diagram = {}
    for name, lines in re.findall(r'^    (\w+)\[.*?\] \{\n(.*?)^    \}', source, re.S | re.M):
        for dtype, column in re.findall(r'^        (\w+) (\w+)', lines, re.M):
            diagram[name, column] = dtype
    assert diagram == {key: value[0].split('(')[0] for key, value in fields.items()}, 'ER/dictionary mismatch'
    relations = set(re.findall(r'^    (\w+) [|o]{2}\.\.[o|{]+ (\w+) :', source, re.M))
    assert len(relations) == 6 and len(diagram) == 32
    print(f'ER/dictionary: {len(diagram)} columns and {len(relations)} relationships')
    return relations


def check_database(database, fields, relations):
    if not re.fullmatch(r'LibrarySystem_Test_[a-zA-Z0-9_]{1,64}', database):
        raise ValueError('Use only the local LibrarySystem_Test_ database')
    query = """
        SET NOCOUNT ON;
        SELECT t.name,c.name,ty.name +
            CASE WHEN ty.name='nvarchar' THEN CONCAT('(',c.max_length/2,')')
                 WHEN ty.name='varchar' THEN CONCAT('(',c.max_length,')')
                 WHEN ty.name='datetime2' THEN CONCAT('(',c.scale,')') ELSE '' END,
            CONVERT(int,c.is_nullable)
        FROM sys.tables t JOIN sys.columns c ON t.object_id=c.object_id
        JOIN sys.types ty ON ty.user_type_id=c.user_type_id WHERE t.schema_id=SCHEMA_ID('dbo');
        SELECT 'FK', OBJECT_NAME(referenced_object_id), OBJECT_NAME(parent_object_id),
               delete_referential_action_desc FROM sys.foreign_keys;
    """
    output = subprocess.check_output(
        ['sqlcmd', '-S', r'.\SQLEXPRESS', '-E', '-C', '-l', '5', '-b', '-d', database,
         '-h', '-1', '-W', '-s', '|', '-Q', query])
    sql_fields, sql_relations = {}, set()
    for line in output.decode('ascii').splitlines():
        if not line.strip():
            continue
        table, col, dtype, flag = line.strip().split('|')
        if table == 'FK':
            assert flag == 'NO_ACTION'
            sql_relations.add((col, dtype))
        else:
            sql_fields[table, col] = dtype, int(flag)
    assert fields == sql_fields, set(fields.items()) ^ set(sql_fields.items())
    assert sql_relations == relations, sql_relations ^ relations
    print(f'{database}: SQL types, sizes, NULL flags and FK relationships match; all deletes NO_ACTION')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run without -O to enable assertions')
    parser = argparse.ArgumentParser()
    parser.add_argument('--database', help='Inspect a local SQL Server Express test database via sqlcmd')
    args = parser.parse_args()
    metadata = dictionary()
    edges = check_entities(metadata)
    if args.database:
        check_database(args.database, metadata, edges)
    check_docs()
