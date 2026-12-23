#!/usr/bin/env python3
"""Write a CFU package (SPEC 12.3) from a bundle that holds one whole competition season.

    python3 tools/make_package.py examples/hockey-season.json examples/packages
        -> examples/packages/demo-hockey-2030-31.cfu

Small and simple on purpose: it shows how the parts of a package fit together. The bundle must hold everything its rows
refer to, and exactly one competition. The result is checked with check_package.py before it is put in place.
Needs: pip install -r requirements.txt.
"""
import collections
import datetime
import hashlib
import json
import os
import shutil
import sys
import tempfile
import zipfile

import pyarrow as pa
import pyarrow.parquet as pq

import check_package
import validate

PACKAGE_VERSION, CFU_VERSION = '0.1', '0.2'
BUNDLE_KEY = {'competition': 'competitions', 'event': 'events', 'segment': 'segments', 'participant': 'participants',
              'result': 'results', 'action': 'actions', 'stat': 'stats', 'sample': 'samples', 'person': 'persons',
              'team': 'teams', 'venue': 'venues', 'crosswalk': 'crosswalk'}
KEY = {'event': ['event_id', 'source'], 'segment': ['segment_id', 'source'], 'participant': ['participant_id', 'source'],
       'result': ['participant_id', 'segment_id', 'judge_participant_id', 'source'], 'action': ['event_id', 'seq', 'source'],
       'stat': ['event_id', 'segment_id', 'participant_id', 'scope', 'person_id', 'team_id', 'stat', 'source'],
       'sample': [], 'person': ['person_id'], 'team': ['team_id'], 'venue': ['venue_id'], 'competition': ['competition'],
       'crosswalk': ['entity', 'source', 'source_id']}
DETAIL = pa.map_(pa.string(), pa.struct([('num', pa.float64()), ('str', pa.string())]))
PRIMARY = ['result', 'participant', 'action', 'stat', 'segment']


def arrow_type(schema):
    """The Parquet type (SPEC 12.1) of one column of a JSON schema."""
    common = validate.STORE[next(u for u in validate.STORE if u.endswith('/common.json'))]['$defs']
    if '$ref' in schema:
        name = schema['$ref'].rsplit('/', 1)[1]
        return DETAIL if name == 'detail' else arrow_type(common[name])
    kind = schema.get('type', 'string')
    if kind == 'array':
        return pa.list_(arrow_type(schema['items']))
    if kind == 'object':
        if 'properties' in schema:
            return pa.struct([(k, arrow_type(v)) for k, v in schema['properties'].items()])
        return pa.map_(pa.string(), pa.float64())      # sample.channels
    if schema.get('format') == 'date':
        return pa.date32()
    if schema.get('format') == 'date-time':
        return pa.timestamp('ms', tz='UTC')
    return {'integer': pa.int64(), 'number': pa.float64(), 'boolean': pa.bool_()}.get(kind, pa.string())


def table_schema(table):
    base = validate.STORE[next(u for u in validate.STORE if u.endswith('/common.json'))]['$defs']['base']['properties']
    own = validate.STORE[next(u for u in validate.STORE if u.endswith(f'/{table}.json'))]['properties']
    return pa.schema([(c, arrow_type(s)) for c, s in {**base, **own}.items()])


def to_arrow(value, kind):
    if value is None:
        return None
    if kind == DETAIL:
        return [(k, {'num': None, 'str': v} if isinstance(v, str) else {'num': float(v), 'str': None}) for k, v in value.items()]
    if pa.types.is_map(kind):
        return [(k, float(v)) for k, v in value.items()]
    if pa.types.is_list(kind):
        return [to_arrow(v, kind.value_type) for v in value]
    if pa.types.is_struct(kind):
        return {f.name: to_arrow(value.get(f.name), f.type) for f in kind}
    if pa.types.is_date(kind):
        return datetime.date.fromisoformat(value)
    if pa.types.is_timestamp(kind):
        t = datetime.datetime.fromisoformat(value.upper().replace('Z', '+00:00'))
        return t.astimezone(datetime.timezone.utc)
    return value


def load_sql(tables, sources):
    out = ['-- Views over this package. Run duckdb inside the package folder, then:  .read load.sql',
           'CREATE SCHEMA IF NOT EXISTS cfu;']
    out += [f"CREATE OR REPLACE VIEW cfu.{t} AS SELECT * FROM read_parquet('tables/{t}.parquet');" for t in tables]
    values = ', '.join(f"({check_package.lit(s)}, {i})" for i, s in enumerate(sources, 1))
    out += [f'CREATE OR REPLACE VIEW cfu.source AS SELECT * FROM (VALUES {values}) v(source, priority);',
            '-- one source per event: the one with the best priority',
            'CREATE OR REPLACE VIEW cfu.event_primary AS SELECT e.* FROM cfu.event e JOIN cfu.source s USING (source)',
            'QUALIFY row_number() OVER (PARTITION BY e.event_id ORDER BY s.priority) = 1;']
    out += [f'CREATE OR REPLACE VIEW cfu.{t}_primary AS SELECT x.* FROM cfu.{t} x '
            'JOIN cfu.event_primary p ON p.event_id = x.event_id AND p.source = x.source;' for t in PRIMARY]
    return '\n'.join(out) + '\n'


def readme(name, pid, rows):
    lines = [f'# {name}', '', f'A Competition Format - Universal (CFU) {CFU_VERSION} package: one season.', '', '| Table | Rows |', '|---|---:|']
    lines += [f'| `tables/{t}.parquet` | {n:,} |' for t, n in rows.items()]
    lines += ['', '`manifest.json` lists every file with its size and sha256. `profile/` holds the vocabulary used here.', '',
              'Open it: unzip the file, start `duckdb` in this folder, then', '', '```sql', '.read load.sql',
              "SELECT date, name, status FROM cfu.event_primary WHERE kind = 'game' ORDER BY date;", '```', '',
              f'From Python, without unpacking: `pandas.read_parquet(zipfile.ZipFile("{pid}.cfu").open("{pid}/tables/event.parquet"))`']
    return '\n'.join(lines) + '\n'


def build(bundle_path, out):
    report = validate.validate_bundle(bundle_path)
    if report.errors:
        report.show()
        return 1
    b = validate.read_json(bundle_path)
    if len(b.get('competitions', [])) != 1:
        print('the bundle must hold exactly one competition')
        return 1
    comp = b['competitions'][0]
    seasons = {e.get('season') for e in b['events'] if e.get('competition') == comp['competition']}
    if len(seasons) != 1 or None in seasons:
        print('the events must name the competition and one season')
        return 1
    season = seasons.pop()
    pid = f"{comp['competition']}-{season}"
    os.makedirs(out, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        root = os.path.join(tmp, pid)
        os.makedirs(os.path.join(root, 'tables'))
        os.makedirs(os.path.join(root, 'profile'))

        def entry(path):
            full = os.path.join(root, path)
            return {'path': path, 'bytes': os.path.getsize(full), 'sha256': check_package.sha(full)}

        tables, rows, per_source = [], {}, collections.defaultdict(dict)
        for table, key in BUNDLE_KEY.items():
            data = b.get(key, [])
            if table == 'crosswalk':        # only accepted links travel
                data = [r for r in data if r['status'] == 'accepted']
            if table == 'sample' and not data:
                continue
            schema = table_schema(table).with_metadata({'cfu.version': CFU_VERSION, 'cfu.table': table, 'cfu.profile': b['profile'],
                                                        'cfu.importer': 'make_package.py'})
            cols = [pa.array([to_arrow(r.get(f.name), f.type) for r in data], type=f.type) for f in schema]
            pq.write_table(pa.Table.from_arrays(cols, schema=schema), os.path.join(root, f'tables/{table}.parquet'), compression='zstd')
            tables.append({'table': table, **entry(f'tables/{table}.parquet'), 'rows': len(data), 'key': KEY[table], 'columns': schema.names})
            rows[table] = len(data)
            for source, n in collections.Counter(r['source'] for r in data).items():
                per_source[source][table] = n
        sources = sorted(per_source)
        chain = validate.resolved(b['profile'])['chain']
        for p in chain:
            shutil.copyfile(os.path.join(validate.PROFILE_DIR, p + '.yaml'), os.path.join(root, 'profile', p + '.yaml'))
        for name, text in (('README.md', readme(f"{comp['name']} {season}", pid, rows)), ('load.sql', load_sql(rows, sources))):
            with open(os.path.join(root, name), 'w', encoding='utf-8', newline='\n') as f:
                f.write(text)
        played = [e for e in b['events'] if e['kind'] not in ('season', 'phase')] or b['events']
        dates = sorted(e['date'] for e in played)
        content = '\n'.join(f"{t['path']} {t['sha256']}" for t in tables)
        final = os.path.join(out, pid + '.cfu')
        digest, version = hashlib.sha256(content.encode()).hexdigest(), 1
        if os.path.exists(final):       # the version goes up only when the content changes
            with zipfile.ZipFile(final) as z:
                old = json.loads(z.read(f'{pid}/manifest.json'))
            version = old['version'] + (old['content_sha256'] != digest)
        manifest = {
            'cfu_package': PACKAGE_VERSION, 'cfu': CFU_VERSION, 'id': pid, 'version': version,
            'created': datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'content_sha256': digest,
            'name': comp['name'], 'sport': played[0]['sport'], 'competition': comp['competition'], 'season': season,
            'gender': sorted({e['gender'] for e in b['events'] if e.get('gender')}), 'first_date': dates[0], 'last_date': dates[-1],
            'profile': b['profile'], 'profile_version': validate.raw_profile(b['profile'])['version'],
            'events': dict(collections.Counter(e['kind'] for e in b['events'])),
            'levels': dict(collections.Counter(f"L{e['level']}" for e in played)),
            'tables': tables, 'files': [entry(p) for p in ['README.md', 'load.sql'] + [f'profile/{p}.yaml' for p in chain]],
            'sources': [{'source': s, 'priority': i, 'rows': per_source[s]} for i, s in enumerate(sources, 1)], 'omitted': []}
        with open(os.path.join(root, 'manifest.json'), 'w', encoding='utf-8', newline='\n') as f:
            json.dump(manifest, f, indent=1, ensure_ascii=False)
        packed = os.path.join(tmp, pid + '.cfu')
        with zipfile.ZipFile(packed, 'w', zipfile.ZIP_STORED) as z:     # Parquet is compressed already
            for path in ['manifest.json'] + [f['path'] for f in manifest['files'] + tables]:
                info = zipfile.ZipInfo(f'{pid}/{path}', (1980, 1, 1, 0, 0, 0))
                info.external_attr = 0o644 << 16
                with open(os.path.join(root, path), 'rb') as f:
                    z.writestr(info, f.read())
        if check_package.main([packed]):
            print('not written: the check failed')
            return 1
        os.replace(packed, final)
    print(f'{final}: version {version}, {sum(rows.values())} rows')
    return 0


if __name__ == '__main__':
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    sys.exit(build(sys.argv[1], sys.argv[2]))
