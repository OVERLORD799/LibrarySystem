"""Validate the contract and examples. Optional tooling, never linked into either application."""
import argparse
import json
import re
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator, FormatChecker
from openapi_spec_validator import OpenAPIV31SpecValidator

ROOT = Path(__file__).resolve().parents[1]
INTERFACES = ROOT / 'docs/04_interfaces'


class UniqueLoader(yaml.SafeLoader):
    def construct_mapping(self, node, deep=False):
        result = super().construct_mapping(node, deep)
        if len(result) != len(node.value):
            raise ValueError(f"duplicate YAML key near {node.start_mark}")
        return result


spec = yaml.load((INTERFACES / 'openapi.yaml').read_text(encoding='utf8'), Loader=UniqueLoader)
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
    matrix = (ROOT / 'docs/01_requirements/traceability_matrix.md').read_text(encoding='utf8')
    ids = set(re.findall(r'^\| ([A-Z]+-\d{3}) \|', matrix, re.M))
    operations, examples, implemented = set(), 0, []
    index = (INTERFACES / 'api_conventions.md').read_text(encoding='utf8')
    service_headers = {name: (ROOT / f'src/server/{name}/contracts.hpp').read_text(encoding='utf8')
                       for name in ('auth', 'books', 'readers', 'loans')}
    error_guide = (INTERFACES / 'error_codes.md').read_text(encoding='utf8')
    for code in components['schemas']['ErrorDetail']['properties']['code']['enum']:
        assert f'| {code} |' in error_guide, code
    for path, verbs in spec['paths'].items():
        for method, operation in verbs.items():
            key = operation['operationId']
            assert index.count(f'| {method.upper()} | `{path}` |') == 1, path
            tag = operation['tags'][0]
            if tag != 'health':
                assert re.search(r'\b' + re.escape(key) + r'\(', service_headers[tag]), key
            assert key not in operations
            operations.add(key)
            assert operation['x-requirements'] and set(operation['x-requirements']) <= ids, key
            assert bool(operation['security']) == (operation['x-permission'] != 'public')
            assert operation['x-implementation-status'] in {'planned', 'implemented'}
            if operation['x-implementation-status'] == 'implemented':
                implemented.append((method, path))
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
    assert implemented == [('get', '/api/health')]
    assert len(operations) == 35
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


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run without -O to enable assertions')
    parser = argparse.ArgumentParser()
    parser.add_argument('--responses', type=Path, nargs='+', help='Smoke-test evidence directories')
    args = parser.parse_args()
    OpenAPIV31SpecValidator(spec).validate()
    check_examples()
    check_negative_examples()
    for directory in args.responses or []:
        for code, name in [('200', 'ready'), ('503', 'unavailable')]:
            actual = json.loads((directory / (name + '.json')).read_text(encoding='utf-8-sig'))
            schema = spec['paths']['/api/health']['get']['responses'][code]['content']['application/json']['schema']
            validator(schema).validate(actual)
            print(f'{directory.name} HTTP {code} captured body valid')
