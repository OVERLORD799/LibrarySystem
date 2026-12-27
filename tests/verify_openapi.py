"""Validate the contract and examples. Optional tooling, never linked into either application."""
import argparse
import json
import re
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator, FormatChecker
from openapi_spec_validator import OpenAPIV31SpecValidator

from stage import Baseline, CURRENT, MANIFEST, ROOT

if not __debug__:
    raise SystemExit('Run without -O to enable assertions')
parser = argparse.ArgumentParser()
parser.add_argument('--stage', default=CURRENT, choices=MANIFEST['stages'])
parser.add_argument('--compare-stage', choices=MANIFEST['stages'], help='Show operation changes since a prior stage')
parser.add_argument('--responses', type=Path, nargs='+', help='Smoke-test evidence directories')
args = parser.parse_args()
base = Baseline(args.stage)
target = base.expected
INTERFACES = ROOT / 'docs/04_interfaces'


class UniqueLoader(yaml.SafeLoader):
    def construct_mapping(self, node, deep=False):
        result = super().construct_mapping(node, deep)
        if len(result) != len(node.value):
            raise ValueError(f"duplicate YAML key near {node.start_mark}")
        return result


spec = yaml.load(base.read(INTERFACES / 'openapi.yaml'), Loader=UniqueLoader)
components = spec['components']


def resolve(value):
    if '$ref' not in value:
        return value
    prefix, group, name = value['$ref'].split('/')[1:]
    assert prefix == 'components'
    return components[group][name]


def validator(schema):
    return Draft202012Validator({'components': components, 'allOf': [schema]},
                                format_checker=FormatChecker())


def check_examples():
    matrix = base.read('docs/01_requirements/traceability_matrix.md')
    ids = set(re.findall(r'^\| ([A-Z]+-\d{3}) \|', matrix, re.M))
    operations, examples, implemented = {}, 0, set()
    assert spec['info']['version'] == target['version']
    assert ids == base.expected_ids()
    index = base.read(INTERFACES / 'api_conventions.md')
    service_headers = {name: base.read(f'src/server/{name}/contracts.hpp')
                       for name in ('auth', 'books', 'readers', 'loans')}
    error_guide = base.read(INTERFACES / 'error_codes.md')
    for code in components['schemas']['ErrorDetail']['properties']['code']['enum']:
        assert f'| {code} |' in error_guide, code
    errors = {code:status for status,code in re.findall(r'^\| (\d{3}) \| ([A-Z_]+) \|', error_guide, re.M)}
    assert set(errors) == set(components['schemas']['ErrorDetail']['properties']['code']['enum'])
    seen_codes = set()
    for path, verbs in spec['paths'].items():
        for method, operation in verbs.items():
            key = operation['operationId']
            assert index.count(f'| {method.upper()} | `{path}` |') == 1, path
            tag = operation['tags'][0]
            if tag != 'health':
                assert re.search(r'\b' + re.escape(key) + r'\(', service_headers[tag]), key
            assert key not in operations
            operations[key] = f"{method.upper()} {path} {operation['x-permission']}"
            if operation['x-permission'] != 'public':
                assert operation['security'] == [{'sessionBearer': []}] and '401' in operation['responses']
            if tag != 'health':
                service = service_headers[tag].split('class ' + {'books':'Book','loans':'Loan',
                    'readers':'Reader','auth':'Auth'}[tag] + 'Service {', 1)[1].split('private:')[0]
                assert re.search(r'\b' + re.escape(key) + r'\(', service), key
            assert operation['x-requirements'] and set(operation['x-requirements']) <= ids, key
            if key == 'getHealth' and args.stage in ('R2-B','R4','R5'):
                assert operation['security'] == [{}, {'sessionBearer': []}]
                assert '401' in operation['responses']
            else:
                assert bool(operation['security']) == (operation['x-permission'] != 'public')
            if args.stage in ('R4', 'R5'):
                assert operation['x-implementation-status'] == 'implemented', key
                assert {'400', '413', '415', '500'} <= set(operation['responses']), key
                assert operation['x-max-body-bytes'] == (655360 if key == 'batchCopies' else 16384), key
            if args.stage in ('R4', 'R5') and key == 'logout':
                assert operation['x-max-body-bytes'] == 16384
                assert set(operation['responses']) == {'200','400','401','413','415','500'}
            if args.stage == 'R2-B' and key in target['implemented']:
                assert operation['x-max-body-bytes'] == 16384
                assert set(operation['responses']) == {'200','400','401','413','415','500','503'}
            assert operation['x-implementation-status'] in {'planned', 'implemented'}
            if operation['x-implementation-status'] == 'implemented':
                implemented.add(key)
            params = [resolve(param) for param in operation['parameters']]
            assert {p['name'] for p in params if p['in'] == 'path'} == set(re.findall(r'{(\w+)}', path))
            for param in params:
                validator(param['schema']).validate(param['example'])
                examples += 1
            if path.startswith('/api/admin/loans'):
                assert method == 'get' and operation['x-permission'] == 'staff_read'
            if path.startswith('/api/loans'):
                assert operation['x-permission'] == 'owner'
                assert all(p['name'] != 'readerId' for p in params)
            responses = operation['responses']
            assert any(code.startswith('2') for code in responses)
            assert any(code.startswith(('4', '5')) for code in responses)
            if args.stage != 'R1':
                table = next(row for row in index.splitlines() if row.startswith(f'| {method.upper()} | {chr(96)}{path}{chr(96)} |'))
                cols = table[2:-2].split(' | ')
                assert len(cols) == 10 and cols[3] == operation['x-permission'] and cols[9] == operation['x-implementation-status']
                assert cols[8].split() == operation['x-requirements']
                assert cols[4] == ('、'.join('{' + t['name'] + '}' if t['in']=='path' else t['name'] for t in params) or '—')
                def schema_name(item):
                    return item['content']['application/json']['schema']['$ref'].rsplit('/',1)[1]
                assert cols[5] == (schema_name(operation['requestBody']) if 'requestBody' in operation else '—')
                assert cols[6] == '、'.join(n+' '+schema_name(b) for n,b in responses.items() if n.startswith('2'))
                assert cols[7] == '、'.join(n for n in responses if not n.startswith('2'))
                if 'requestBody' in operation:
                    assert operation['requestBody']['required'] and '413' in responses
                    expected_limit = target['maxBatchBytes' if key=='batchCopies' else 'maxStandardBytes']
                    assert operation['x-max-body-bytes'] == expected_limit
            for status, entry in responses.items():
                if status[0] not in '45':
                    continue
                media = resolve(entry)['content']['application/json']
                items = [media['example']] if 'example' in media else [e['value'] for e in media['examples'].values()]
                for sample in items:
                    code = sample['error']['code']
                    assert errors[code] == status, (code,status)
                    seen_codes.add(code)
            bodies = [resolve(res) for res in responses.values()]
            if 'requestBody' in operation:
                bodies.append(resolve(operation['requestBody']))
            for body in bodies:
                media = body['content']['application/json']
                samples = [media['example']] if 'example' in media else [
                    record['value'] for record in media['examples'].values()]
                assert samples
                for sample in samples:
                    validator(media['schema']).validate(sample)
                    examples += 1
    assert set(errors) == seen_codes, set(errors) ^ seen_codes
    catalog = {**MANIFEST['routes'], **target.get('routeOverrides', {})}
    routes = {name: catalog[name] for name in target['operations']}
    assert len(routes) == len(target['operations']) == len(operations)
    assert operations == routes, operations.items() ^ routes.items()
    assert implemented == set(target['implemented']), implemented
    if args.stage in ('R4', 'R5'):
        assert implemented == set(operations) and len(implemented) == 36
    print(args.stage, 'exact route + permission set matched, implemented:', sorted(implemented))
    print(f"OpenAPI 3.1: {len(spec['paths'])} paths, {len(operations)} operations, "
          f"{len(components['schemas'])} schemas, {examples} parameter/body examples validated")


def check_negative_examples():
    schemas = components['schemas']
    assert not validator(schemas['BorrowRequest']).is_valid({'readerId': 2, 'bookId': 1})
    assert not validator(schemas['CopyInput']).is_valid({'shelfLocation': 'A', 'isBorrowed': False})
    loan = spec['paths']['/api/loans']['post']['responses']['201']['content']['application/json']['example']
    assert not validator(schemas['Loan']).is_valid({**loan, 'status': 'RETURNED'})
    assert not validator(schemas['Loan']).is_valid({**loan, 'cancelledAt': loan['borrowedAt']})
    session = spec['paths']['/api/auth/login']['post']['responses']['200']['content']['application/json']['example']
    assert not validator(schemas['Session']).is_valid({**session, 'role': 'ADMIN'})
    assert not validator(schemas['Session']).is_valid({**session, 'readerId': None})
    print('Six invalid request/response examples rejected by schema')



def check_p1():
    from datetime import datetime, timedelta
    schemas = components['schemas']
    def sample(path, method='post'):
        return spec['paths'][path][method]['requestBody']['content']['application/json']['example']
    def returned(path, method, status):
        return spec['paths'][path][method]['responses'][status]['content']['application/json']['example']
    session = returned('/api/auth/login','post','200')
    issued = re.search(r'\d{4}-\d\d-\d\dT[0-9:.]+Z',schemas['Session']['description'])
    assert issued and datetime.fromisoformat(session['expiresAt']) - datetime.fromisoformat(issued[0]) == timedelta(hours=2)
    batch_path = '/api/copies/batch'
    examples = spec['paths'][batch_path]['post']['requestBody']['content']['application/json']['examples']
    preview, write = (examples[key]['value'] for key in ('Preview', 'Commit'))
    assert preview['previewOnly'] is True and write == dict(preview, previewOnly=False)
    items = preview['items']
    total = sum(item['quantity'] for item in items)
    assert 1 <= total <= target['maxBatchCopies'] and len({r['bookId'] for r in items}) > 1
    assert returned(batch_path, 'post', '200') == {'recordCount':len(items), 'totalCopies':total}
    copies = returned(batch_path, 'post', '201')['copies']
    assert len({c['copyId'] for c in copies}) == total and not any(c['isBorrowed'] for c in copies)
    assert [(c['bookId'],c['shelfLocation']) for c in copies] == [
        (r['bookId'],r['shelfLocation']) for r in items for _ in range(r['quantity'])]
    print('Sample invariants: fixed 2h session, preview totals, ordered distinct committed copies')
    reader = sample('/api/readers')
    profile = sample('/api/readers/{readerId}', 'put')
    category = sample('/api/reader-categories')
    loan = returned('/api/loans','post','201')
    book = sample('/api/books')
    row = dict(bookId=1, quantity=1, shelfLocation='架', sourceLine=2)
    batch = dict(previewOnly=True, items=[row])
    limit = target['maxBatchCopies']
    login = sample('/api/auth/login')
    invalid = [
        ('LoginRequest', dict(login, role='ADMIN')),
        ('ReaderCreate', profile), ('ReaderCreate', dict(reader, role='ADMIN')),
        ('ReaderCreate', dict(reader, loginName='other')), ('ReaderCreate', dict(reader, initialPassword='')),
        ('ReaderInput', reader), ('ReaderInput', dict(profile, isEnabled=True)),
        ('ReaderCategoryInput',dict(category,maxBorrowCount=0)),
        ('ReaderCategoryInput',dict(category,borrowPeriodDays=-1)),
        ('ReaderCategoryInput',dict(category,borrowPeriodDays=32768)),
        ('BookCreate',dict(book,isbn='123')), ('CopyInput',dict(shelfLocation='A',isbn=None)),
        ('CopyBatchRequest',dict(items=[row])), ('CopyBatchRequest',dict(batch,items=[])),
        ('CopyBatchRequest',dict(batch,items=[row]*(limit+1))),
        ('BorrowRequest',dict(bookId=1,dueAt=loan['dueAt'])),
        ('Loan',dict(loan,dueAt=None)), ('Loan',dict(loan,borrowPeriodDaysSnapshot=0)),
        ('Loan',dict(loan,readerCategorySnapshot=' ')), ('Loan',dict(loan,readerCategoryName='A')),
        ('Loan',{k:v for k,v in loan.items() if k!='currentReaderCategoryName'}),
        ('ReturnedLoan',dict(returned('/api/loans/{loanId}/return','post','200'),isOverdue=True)),
        ('ErrorDetail',dict(code='INVALID_BATCH',message='无行位置')),
    ]
    for bad in [dict(quantity=i) for i in (0,-1,1.5,limit+1)] + [
            dict(bookId=0),dict(shelfLocation=' '),dict(shelfLocation='架'*81),dict(sourceLine=0)]:
        invalid.append(('CopyBatchItem', dict(row,**bad)))
    for name, obj in invalid:
        assert not validator(schemas[name]).is_valid(obj), name
    for v in ('',' \t',None,'9780000000019','123456789X'):
        validator(schemas['BookCreate']).validate(dict(book,isbn=v))
    assert not validator(schemas['Book']).is_valid(dict(returned('/api/books','post','201'), isbn=' '))
    assert schemas['ReaderCreate']['properties']['initialPassword']['writeOnly']
    assert schemas['LoginRequest']['properties']['password']['writeOnly']
    for name in ('Reader','Session','Loan'):
        assert not re.search('password|initialPassword',str(schemas[name]),re.I)
    for path, verbs in spec['paths'].items():
        for method,operation in verbs.items():
            if operation['tags'][0]!='loans':
                continue
            for status, response in operation['responses'].items():
                if not status.startswith('2'):
                    continue
                ex=response['content']['application/json']['example']
                for item in ex.get('items',[ex]):
                    start=datetime.fromisoformat(item['borrowedAt'])
                    assert datetime.fromisoformat(item['dueAt']) == start + timedelta(days=item['borrowPeriodDaysSnapshot'])
                    if item['cancelledAt']:
                        assert timedelta(0) <= datetime.fromisoformat(item['cancelledAt'])-start <= timedelta(minutes=10)
                    if item['returnedAt']:
                        assert datetime.fromisoformat(item['returnedAt'])>=start
                    if 'items' in ex:
                        as_of=datetime.fromisoformat('2026-11-15T10:00:00Z')
                        assert item['isOverdue']==(item['status']=='BORROWED' and as_of>datetime.fromisoformat(item['dueAt']))
    # Require all three layers to agree on types, integral ranges and public spellings.
    dictionary = base.read('docs/03_database/data_dictionary.md')
    headers = '\n'.join(base.read(f'src/server/{name}/contracts.hpp')
                         for name in ('auth','books','readers','loans'))
    for name, field, sql, cpp in [
        ('ReaderCategory','maxBorrowCount','smallint','int16_t'),
        ('ReaderCategory','borrowPeriodDays','smallint','int16_t'),
        ('ActiveLoan','borrowPeriodDaysSnapshot','smallint','int16_t'),
        ('ActiveLoan','readerCategorySnapshot','nvarchar(60)','string'),
        ('ActiveLoan','dueAt','datetime2(3)','Instant')]:
        column=field[0].upper()+field[1:]
        assert f'| {column} | {sql} | 否 |' in dictionary
        assert re.search(r'\b'+cpp+r'\s+[^;{}]*\b'+field+r'\b',headers),field
        for sch in (['ReaderCategory','ReaderCategoryInput'] if name=='ReaderCategory'
                    else ['ActiveLoan','ReturnedLoan','CancelledLoan']):
            assert field in schemas[sch]['required']
            prop=schemas[sch]['properties'][field]
            if sql=='smallint':
                assert (prop['type'],prop['minimum'],prop['maximum'])==('integer',1,32767)
            elif sql.startswith('nvarchar'):
                assert prop['type']=='string' and prop['maxLength']==60
            else:
                assert prop['type']=='string' and prop['format']=='date-time'
    assert 'readerCategoryName' not in headers and 'currentReaderCategoryName' in headers
    domain=base.read('include/library/domain.hpp')
    for code in schemas['ErrorDetail']['properties']['code']['enum']:
        names=code.lower().split('_')
        enum=names[0]+''.join(n.title() for n in names[1:])
        assert re.search(r'\b'+('databaseUnavailable' if code=='DB_UNAVAILABLE' else enum)+r'\b',domain),code
    print(f'P1: {len(invalid)} additional negative checks, ISBN variants, UTC terms, SQL/C++ fields and errors matched')
    # This is a transport budget test, not a CSV implementation or HTTP route test.
    peak=dict(previewOnly=True,items=[dict(row,bookId=2147483647,sourceLine=2147483647,
                                           shelfLocation='架'*80)]*limit)
    validator(schemas['CopyBatchRequest']).validate(peak)
    sizes=[len(json.dumps(peak,ensure_ascii=esc,separators=(',',':')).encode('utf8'))
           for esc in (False,True)]
    assert target['maxStandardBytes'] < min(sizes) <= max(sizes) < target['maxBatchBytes']
    single=dict(batch,items=[dict(row,quantity=limit)])
    validator(schemas['CopyBatchRequest']).validate(single)
    print(f'API-02: {limit} records, UTF-8={sizes[0]}, escaped={sizes[1]}, budget={target["maxBatchBytes"]} bytes')


def compare_contracts(previous):
    """Contrast operation objects as authored, then include the effect of local component changes."""
    old = yaml.load(Baseline(previous).read(INTERFACES / 'openapi.yaml'), Loader=UniqueLoader)

    def operations(doc):
        return {(verb, path): op for path, verbs in doc['paths'].items() for verb, op in verbs.items()}

    def expand(doc, value, active=()):
        if isinstance(value, list):
            return [expand(doc, item, active) for item in value]
        if not isinstance(value, dict):
            return value
        ref = value.get('$ref')
        rest = {k:expand(doc, v, active) for k,v in value.items() if k != '$ref'}
        if not ref or ref in active:
            return value if ref else rest
        assert ref.startswith('#/components/')
        target_schema = doc
        for part in ref[2:].split('/'):
            target_schema = target_schema[part]
        expanded = expand(doc, target_schema, (*active, ref))
        return [expanded, rest] if rest else expanded

    before, after = operations(old), operations(spec)
    common = before.keys() & after.keys()
    direct = sorted(after[k]['operationId'] for k in common if before[k] != after[k])
    effective = sorted(after[k]['operationId'] for k in common
                       if expand(old, before[k]) != expand(spec, after[k]))
    print('Delta', previous, '->', args.stage, 'added', sorted(after.keys()-before.keys()),
          'removed', sorted(before.keys()-after.keys()))
    print('Direct changes', len(direct), ','.join(direct))
    print('With shared definitions', len(effective), 'unchanged',
          sorted(after[key]['operationId'] for key in common if after[key]['operationId'] not in effective))
    if (previous, args.stage) == ('R4', 'R5'):
        assert before.keys() == after.keys() and not direct and not effective
        assert old == spec, 'R5 packaging must preserve the reviewed API contract'
    if previous == 'R2-B' and args.stage in ('R4', 'R5'):
        assert before.keys() == after.keys() and 'logout' in direct
        for key in before:
            for field in ('operationId', 'x-permission', 'security', 'parameters', 'requestBody'):
                assert before[key].get(field) == after[key].get(field), (key, field)
            for status, response in before[key]['responses'].items():
                if status.startswith('2'):
                    assert after[key]['responses'][status] == response
    if (previous, args.stage) == ('R2-A', 'R2-B'):
        assert before.keys() == after.keys()
        assert set(direct) == {'getHealth', 'login', 'logout', 'updateReader'}
        for status in ('200','503'):
            assert before['get','/api/health']['responses'][status] == after['get','/api/health']['responses'][status]
        assert after['put','/api/readers/{readerId}']['responses']['409']['$ref'].endswith('/ReaderConflict')
    if (previous, args.stage) == ('R1', 'R2-A'):
        assert before.keys() <= after.keys()
        assert before['get','/api/health']['operationId'] not in effective


if __name__ == '__main__':
    OpenAPIV31SpecValidator(spec).validate()
    check_examples()
    check_negative_examples()
    if args.compare_stage:
        compare_contracts(args.compare_stage)
    if args.stage != 'R1':
        check_p1()
    for directory in args.responses or []:
        for code, name in [('200', 'ready'), ('503', 'unavailable')]:
            actual = json.loads((directory / (name + '.json')).read_text(encoding='utf-8-sig'))
            schema = spec['paths']['/api/health']['get']['responses'][code]['content']['application/json']['schema']
            validator(schema).validate(actual)
            print(f'{directory.name} HTTP {code} captured body valid')
