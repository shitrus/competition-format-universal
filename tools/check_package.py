#!/usr/bin/env python3
"""Check a CFU package (SPEC 12.3): a folder or a .cfu.   python3 tools/check_package.py <package> [...]

Needs: pip install -r requirements.txt. Exit code 1 when any package has an error. Checks: the manifest against
schema/package.json; every file's size and sha256, nothing missing and nothing unlisted; row counts; the columns of every
table against schema/<table>.json; keys unique; every reference inside the package resolves; no merged (superseded) ids; sources, omissions, and credits when the package carries them.
"""
import hashlib
import json
import os
import sys
import tempfile
import zipfile

import duckdb
import jsonschema

HERE = os.path.dirname(os.path.abspath(__file__))
SCHEMA = os.path.join(HERE, '..', 'schema')
SEASON = ['event', 'segment', 'participant', 'result', 'action', 'stat', 'sample']
REQUIRED = ['competition', 'event', 'participant', 'result', 'segment', 'action', 'stat', 'person', 'team', 'venue', 'crosswalk']
# column -> (table, column) it must exist in
REFS = {'event_id': ('event', 'event_id'), 'parent_event_id': ('event', 'event_id'),
        'segment_id': ('segment', 'segment_id'), 'parent_segment_id': ('segment', 'segment_id'),
        'participant_id': ('participant', 'participant_id'), 'parent_participant_id': ('participant', 'participant_id'),
        'judge_participant_id': ('participant', 'participant_id'), 'person_id': ('person', 'person_id'),
        'person2_id': ('person', 'person_id'), 'team_id': ('team', 'team_id'), 'parent_team_id': ('team', 'team_id'),
        'governing_body_id': ('team', 'team_id'), 'venue_id': ('venue', 'venue_id'), 'home_venue_id': ('venue', 'venue_id'),
        'parent_competition': ('competition', 'competition')}
SOFT = {'segment_id', 'parent_segment_id', 'participant_id'}   # a source may name a period or a bench it has no row for


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def read_json(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def lit(s):
    """A string as an SQL literal. A manifest comes from someone else, so nothing from it goes into SQL unquoted."""
    return "'" + str(s).replace("'", "''") + "'"


def ident(s):
    return '"' + str(s).replace('"', '""') + '"'


def spec_columns(table):
    base = read_json(os.path.join(SCHEMA, 'common.json'))['$defs']['base']['properties']
    return set(base) | set(read_json(os.path.join(SCHEMA, table + '.json'))['properties'])


def check(root):
    err, warn = [], []
    mp = os.path.join(root, 'manifest.json')
    if not os.path.isfile(mp):
        return ['no manifest.json'], []
    m = read_json(mp)
    for e in jsonschema.Draft202012Validator(read_json(os.path.join(SCHEMA, 'package.json'))).iter_errors(m):
        err.append(f"manifest {'/'.join(map(str, e.path))}: {e.message[:200]}")
    if err:
        return err, warn
    listed = {'manifest.json'}
    for f in m['tables'] + m['files']:
        listed.add(f['path'])
        p = os.path.join(root, f['path'])
        if not os.path.isfile(p):
            err.append(f"missing file {f['path']}")
        elif os.path.getsize(p) != f['bytes'] or sha(p) != f['sha256']:
            err.append(f"{f['path']} does not match its sha256")
    for d, _, fs in os.walk(root):
        for f in fs:
            rel = os.path.relpath(os.path.join(d, f), root)
            if rel not in listed:
                err.append(f'unlisted file {rel}')
    content = hashlib.sha256('\n'.join(f"{t['path']} {t['sha256']}" for t in m['tables']).encode()).hexdigest()
    if content != m['content_sha256']:
        err.append('content_sha256 does not match the tables')
    have = {t['table']: t for t in m['tables']}
    err += [f'missing table {t}' for t in REQUIRED if t not in have]
    if err:
        return err, warn
    con = duckdb.connect()
    q = lambda s: con.execute(s).fetchall()
    for t, i in have.items():
        con.execute(f"CREATE VIEW {t} AS SELECT * FROM read_parquet({lit(os.path.join(root, i['path']))})")
        if q(f'SELECT count(*) FROM {t}')[0][0] != i['rows']:
            err.append(f'{t}: row count differs from the manifest')
        if [r[0] for r in q(f'DESCRIBE {t}')] != i['columns']:
            err.append(f'{t}: columns differ from the manifest')
        want = spec_columns(t)
        if set(i['columns']) != want:
            err.append(f"{t}: columns differ from the spec: extra {sorted(set(i['columns']) - want)}, missing {sorted(want - set(i['columns']))}")
        if not set(i['key']) <= set(i['columns']):
            err.append(f'{t}: the key names columns the table does not have')
        elif i['key']:
            n = q(f"SELECT count(*) FROM (SELECT 1 FROM {t} GROUP BY {', '.join(map(ident, i['key']))} HAVING count(*) > 1)")[0][0]
            if n:
                err.append(f'{t}: {n} repeated keys')
    if err:
        return err, warn
    src = {s['source'] for s in m['sources']}
    for t, i in have.items():
        bad = [r[0] for r in q(f'SELECT DISTINCT source FROM {t}') if r[0] not in src]
        if bad:
            err.append(f'{t}: sources not in the manifest: {bad}')
        if 'superseded_by' in i['columns'] and q(f'SELECT count(superseded_by) FROM {t}')[0][0]:
            err.append(f'{t}: merged ids left in')
        for c, (rt, rc) in REFS.items():
            if c in i['columns'] and (t, c) != (rt, rc):
                n = q(f'SELECT count(*) FROM {t} WHERE {c} IS NOT NULL AND {c} NOT IN (SELECT {rc} FROM {rt})')[0][0]
                if n:
                    (warn if c in SOFT else err).append(f'{t}.{c}: {n} values with no {rt} row')
    for c, rt in (('person_id', 'person'), ('team_id', 'team')):
        n = q(f'SELECT count(*) FROM (SELECT unnest(actors) AS a FROM action) WHERE a.{c} IS NOT NULL AND a.{c} NOT IN (SELECT {c} FROM {rt})')[0][0]
        if n:
            err.append(f'action.actors.{c}: {n} values with no {rt} row')
    for e in ('person', 'team', 'venue', 'event', 'competition'):
        col = 'competition' if e == 'competition' else e + '_id'
        n = q(f"SELECT count(*) FROM crosswalk WHERE entity = '{e}' AND shared_id NOT IN (SELECT {col} FROM {e})")[0][0]
        if n:
            err.append(f'crosswalk: {n} {e} rows point outside the package')
    for t in SEASON:
        if t in have:
            other = f"competition IS DISTINCT FROM {lit(m['competition'])} OR season IS DISTINCT FROM {lit(m['season'])}"
            n = q(f'SELECT count(*) FROM {t} WHERE {other}')[0][0]
            if n and t == 'event':      # allowed only for the parents the season's own events hang under
                n = q('SELECT count(*) FROM event e WHERE (' + other + ') AND e.event_id NOT IN (SELECT parent_event_id FROM event WHERE parent_event_id IS NOT NULL)')[0][0]
            if n:
                err.append(f'{t}: {n} rows of another competition or season')
    for o in m['omitted']:
        if o['what'] == 'action.text' and o['sources']:
            n = q("SELECT count(text) FROM action WHERE source IN (" + ', '.join(map(lit, o['sources'])) + ')')[0][0]
            if n:
                err.append(f'action.text: {n} rows present that the manifest says are left out')
    if ('credits' in m) != ('CREDITS.md' in listed):
        err.append('credits need both the manifest list and CREDITS.md')
    return err, warn


def main(paths):
    rc = 0
    for p in paths:
        with tempfile.TemporaryDirectory() as d:
            root = p
            if os.path.isfile(p):
                with zipfile.ZipFile(p) as z:
                    if any(n.startswith('/') or '..' in n.split('/') for n in z.namelist()):
                        print('FAIL', p, '\n  error: unsafe path in the zip')
                        rc = 1
                        continue
                    z.extractall(d)
                tops = os.listdir(d)
                root = os.path.join(d, tops[0]) if len(tops) == 1 else d
            err, warn = check(root)
            print('FAIL' if err else 'OK  ', os.path.basename(os.path.normpath(p)))
            for w in warn:
                print('  warn:', w)
            for e in err:
                print('  error:', e)
            rc |= bool(err)
    return rc


if __name__ == '__main__':
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1:]))
