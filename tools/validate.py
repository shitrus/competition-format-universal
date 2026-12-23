#!/usr/bin/env python3
"""Validate CFU 0.2 bundles (and the profile files) against the schemas and profile vocabulary.

    python3 tools/validate.py                      # profiles + every examples/*.json
    python3 tools/validate.py path/to/bundle.json  # one bundle

Exit code 0 when there are no errors (warnings are printed but allowed).
Needs: pip install -r requirements.txt
"""
import glob
import json
import os
import sys

import jsonschema
import referencing
import yaml

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
SCHEMA_DIR = os.path.join(ROOT, 'schema')
PROFILE_DIR = os.path.join(ROOT, 'profiles')
TOP_LEVEL_EVENT_KINDS = {'game', 'match', 'bout'}   # two-sided leaf events


def read_json(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def read_yaml(path):
    with open(path, encoding='utf-8') as f:
        return yaml.safe_load(f)


def load_schemas():
    store = {}
    for p in glob.glob(os.path.join(SCHEMA_DIR, '*.json')):
        s = read_json(p)
        store[s['$id']] = s
    return store


STORE = load_schemas()
REGISTRY = referencing.Registry().with_resources(
    (uri, referencing.Resource.from_contents(s)) for uri, s in STORE.items())


def validator_for(name):
    schema = next(s for s in STORE.values() if s['$id'].endswith('/' + name))
    return jsonschema.Draft202012Validator(schema, registry=REGISTRY, format_checker=jsonschema.FormatChecker())


def merge(parent, child):
    """Profile inheritance: dicts merge recursively, lists are unioned in order, scalars from the child win."""
    if isinstance(parent, dict) and isinstance(child, dict):
        out = dict(parent)
        for k, v in child.items():
            out[k] = merge(parent[k], v) if k in parent else v
        return out
    if isinstance(parent, list) and isinstance(child, list):
        return parent + [x for x in child if x not in parent]
    return child if child is not None else parent


_profiles = {}


def raw_profile(pid):
    if pid not in _profiles:
        _profiles[pid] = read_yaml(os.path.join(PROFILE_DIR, pid + '.yaml'))
    return _profiles[pid]


def resolved(pid):
    p = raw_profile(pid)
    base = resolved(p['extends']) if p.get('extends') else {}
    out = merge(base, {k: v for k, v in p.items() if k not in ('extends',)})
    out['chain'] = (base.get('chain') or []) + [pid]
    return out


class Report:
    def __init__(self, name):
        self.name, self.errors, self.warnings = name, [], []

    def err(self, msg): self.errors.append(msg)
    def warn(self, msg): self.warnings.append(msg)

    def show(self):
        status = 'OK' if not self.errors else 'FAIL'
        print(f'{status}  {self.name}  ({len(self.errors)} errors, {len(self.warnings)} warnings)')
        for m in self.errors: print('   error:', m)
        for m in self.warnings: print('   warn: ', m)


def check_detail(rep, where, detail, allowed):
    for k, v in (detail or {}).items():
        if k.startswith('x_'):
            rep.warn(f'{where}: ungoverned detail key {k}')
            continue
        spec = allowed.get(k)
        if not spec:
            rep.err(f'{where}: detail key {k} not allowed by the profile')
            continue
        t = spec['type']
        ok = ((t == 'int' and isinstance(v, int) and not isinstance(v, bool)) or
              (t == 'float' and isinstance(v, (int, float)) and not isinstance(v, bool)) or
              (t == 'string' and isinstance(v, str)) or (t == 'bool' and isinstance(v, bool)))
        if not ok:
            rep.err(f'{where}: detail {k}={v!r} is not {t}')


def validate_bundle(path):
    rep = Report(os.path.relpath(path, ROOT))
    b = read_json(path)
    for e in sorted(validator_for('bundle.json').iter_errors(b), key=lambda e: list(e.path)):
        rep.err(f"schema at /{'/'.join(map(str, e.path))}: {e.message[:200]}")
    if rep.errors:
        return rep
    if not os.path.isfile(os.path.join(PROFILE_DIR, b['profile'] + '.yaml')):
        rep.err(f"no profile {b['profile']} in profiles/")
        return rep
    P = resolved(b['profile'])
    dk = P.get('detail_keys', {})
    events = {e['event_id']: e for e in b.get('events', [])}
    segs = {s['segment_id']: s for s in b.get('segments', [])}
    parts = {p['participant_id']: p for p in b.get('participants', [])}
    persons = {p['person_id'] for p in b.get('persons', [])}
    teams = {t['team_id'] for t in b.get('teams', [])}
    stat_names = {s['name'] for s in P.get('stats', [])}
    seg_kinds = P.get('segment_kinds', {})
    atypes = P.get('action_types', {})
    rstat = set(P.get('result', {}).get('statuses', []))
    methods = set(P.get('result', {}).get('methods', []))

    def ref(where, kind, val, known):
        if val and val not in known:
            (rep.warn if kind in ('person', 'team') else rep.err)(f'{where}: {kind} {val} not in this bundle')

    for e in events.values():
        w = f"event {e['event_id']}"
        if e['kind'] not in P.get('event_kinds', []):
            rep.err(f"{w}: kind {e['kind']} not used by profile {b['profile']}")
        if e.get('parent_event_id') and e['parent_event_id'] not in events:
            rep.warn(f"{w}: parent event {e['parent_event_id']} not in this bundle")
        if e.get('discipline') and P.get('disciplines') and e['discipline'] not in P['disciplines']:
            rep.err(f"{w}: discipline {e['discipline']} not in profile")
        check_detail(rep, w, e.get('detail'), dk.get('event', {}))
    for s in segs.values():
        w = f"segment {s['segment_id']}"
        ref(w, 'event', s['event_id'], events)
        if s['kind'] not in seg_kinds:
            rep.err(f"{w}: kind {s['kind']} not in profile segment_kinds")
        if s.get('parent_segment_id'):
            ref(w, 'segment', s['parent_segment_id'], segs)
        if not s['segment_id'].startswith(s['event_id'] + '/'):
            rep.err(f'{w}: id does not start with its event id')
        check_detail(rep, w, s.get('detail'), dk.get('segment', {}))
    pdetail = merge(P.get('participant', {}).get('detail', {}), dk.get('participant', {}))
    for p in parts.values():
        w = f"participant {p['participant_id']}"
        ref(w, 'event', p['event_id'], events)
        ref(w, 'person', p.get('person_id'), persons)
        ref(w, 'team', p.get('team_id'), teams)
        if p.get('parent_participant_id'):
            ref(w, 'participant', p['parent_participant_id'], parts)
        pos = P.get('participant', {}).get('positions')
        if p.get('position') and pos and p['position'] not in pos:
            rep.err(f"{w}: position {p['position']} not in profile")
        check_detail(rep, w, p.get('detail'), pdetail)
    for r in b.get('results', []):
        w = f"result {r['participant_id']} {r.get('segment_id') or '(event)'}"
        ref(w, 'event', r['event_id'], events)
        ref(w, 'participant', r['participant_id'], parts)
        if r.get('segment_id'):
            ref(w, 'segment', r['segment_id'], segs)
        if r['status'] not in rstat:
            rep.err(f"{w}: status {r['status']} not in profile")
        if r.get('method') and methods and r['method'] not in methods:
            rep.err(f"{w}: method {r['method']} not in profile")
        if r.get('award') in ('gold', 'silver', 'bronze') and not events.get(r['event_id'], {}).get('medal_event'):
            rep.err(f'{w}: medal on an event that is not a medal event')
        if r.get('judge_participant_id'):
            ref(w, 'participant', r['judge_participant_id'], parts)
            if parts.get(r['judge_participant_id'], {}).get('role') != 'judge':
                rep.err(f'{w}: judge_participant_id does not point at a participant with role judge')
            if r.get('rank') is not None or r.get('award'):
                rep.err(f"{w}: a judge's mark carries no rank or award")
        check_detail(rep, w, r.get('detail'), dk.get('result', {}))
    # actions
    by_event = {}
    for a in b.get('actions', []):
        by_event.setdefault((a['event_id'], a['source']), []).append(a)
        w = f"action {a['event_id']}#{a['seq']}"
        ref(w, 'event', a['event_id'], events)
        if a.get('segment_id'):
            ref(w, 'segment', a['segment_id'], segs)
        ref(w, 'person', a.get('person_id'), persons)
        ref(w, 'person', a.get('person2_id'), persons)
        t = atypes.get(a['type'])
        if not t:
            rep.err(f"{w}: action type {a['type']} not in profile")
            continue
        if a.get('class') != t['class']:
            rep.err(f"{w}: class {a.get('class')} is not the class of {a['type']} ({t['class']})")
        if a.get('outcome') and t.get('outcomes') and a['outcome'] not in t['outcomes']:
            rep.err(f"{w}: outcome {a['outcome']} not allowed for {a['type']}")
        if a.get('subtype') and t.get('subtypes') and a['subtype'] not in t['subtypes']:
            rep.err(f"{w}: subtype {a['subtype']} not allowed for {a['type']}")
        for act in a.get('actors', []):
            if t.get('actor_roles') is not None and act['role'] not in t['actor_roles']:
                rep.err(f"{w}: actor role {act['role']} not allowed for {a['type']}")
            ref(w, 'person', act.get('person_id'), persons)
        check_detail(rep, w, a.get('detail'), merge(t.get('detail', {}), dk.get('action', {})))
    for key, acts in by_event.items():
        seqs = [a['seq'] for a in acts]
        if seqs != sorted(seqs) or len(set(seqs)) != len(seqs):
            rep.err(f'actions of {key}: seq not unique and increasing')
        known = set()
        last = (None, None)
        for a in acts:
            if a.get('parent_seq') is not None and a['parent_seq'] not in known:
                rep.err(f"action {a['event_id']}#{a['seq']}: parent_seq {a['parent_seq']} is not an earlier action")
            known.add(a['seq'])
            s1, s2 = a.get('score1'), a.get('score2')
            if s1 is not None and s2 is not None:
                if last[0] is not None and (s1 < last[0] or s2 < last[1]):
                    rep.err(f"action {a['event_id']}#{a['seq']}: running score went down")
                last = (s1, s2)
    streams = P.get('sample_streams') or {}
    for i, m in enumerate(b.get('samples', [])):
        w = f"sample {i} of {m['event_id']}"
        ref(w, 'event', m['event_id'], events)
        if m.get('participant_id'):
            ref(w, 'participant', m['participant_id'], parts)
        if m['stream'] not in streams:
            rep.err(f"{w}: stream {m['stream']} not in profile sample_streams")
            continue
        if m.get('wallclock') is None and m.get('elapsed_ms') is None:
            rep.err(f'{w}: needs wallclock or elapsed_ms')
        for k in m.get('channels') or {}:
            if k not in (streams[m['stream']].get('channels') or {}):
                rep.err(f"{w}: channel {k} not defined for stream {m['stream']}")
    for s in b.get('stats', []):
        if s['stat'] not in stat_names:
            rep.err(f"stat {s['stat']}: not in the profile's stat dictionary")
        check_detail(rep, f"stat {s['stat']}", s.get('detail'), dk.get('stat', {}))
    for e in events.values():
        if e['kind'] in TOP_LEVEL_EVENT_KINDS:
            comp = [p for p in parts.values() if p['event_id'] == e['event_id'] and p['role'] == 'competitor']
            if comp and sorted(p['slot'] for p in comp) != [1, 2]:
                rep.err(f"event {e['event_id']}: two-sided event needs competitor slots 1 and 2")
    # linescore check where both levels exist
    finals = {(r['event_id'], r['participant_id']): r.get('score') for r in b.get('results', [])
              if not r.get('segment_id') and not r.get('judge_participant_id')}
    tops = {}
    for r in b.get('results', []):
        s = segs.get(r.get('segment_id') or '')
        if s and not s.get('parent_segment_id') and seg_kinds.get(s['kind'], {}).get('top_level') and r.get('score') is not None \
                and not r.get('judge_participant_id'):
            tops.setdefault((r['event_id'], r['participant_id']), []).append(r['score'])
    for k, scores in tops.items():
        n_top = len([s for s in segs.values() if s['event_id'] == k[0] and not s.get('parent_segment_id')
                     and seg_kinds.get(s['kind'], {}).get('top_level')])
        if finals.get(k) is not None and len(scores) == n_top and sum(scores) != finals[k] and \
                'linescore-sums-to-final' in P.get('checks', []):
            rep.err(f'linescore of {k[1]} adds to {sum(scores)}, final is {finals[k]}')
    for x in b.get('crosswalk', []):
        if x['status'] == 'accepted' and x['method'] in ('name-team-season', 'name-only'):
            rep.err(f"crosswalk {x['source']}:{x['source_id']}: method {x['method']} cannot be accepted automatically")
    return rep


def validate_profiles():
    rep = Report('profiles/*.yaml')
    v = validator_for('profile.json')
    ids = set()
    for p in sorted(glob.glob(os.path.join(PROFILE_DIR, '*.yaml'))):
        doc = read_yaml(p)
        ids.add(doc['id'])
        if doc['id'] != os.path.basename(p)[:-5]:
            rep.err(f'{os.path.basename(p)}: id {doc["id"]} does not match the file name')
        for e in v.iter_errors(doc):
            rep.err(f"{os.path.basename(p)} at /{'/'.join(map(str, e.path))}: {e.message[:200]}")
    core = raw_profile('core')
    known_checks = set(core['check_definitions'])
    for pid in sorted(ids):
        P = resolved(pid)
        for c in P.get('checks', []):
            if c not in known_checks:
                rep.err(f'{pid}: unknown check {c}')
        if P['chain'][0] != 'core':
            rep.err(f'{pid}: does not inherit from core')
        for name, t in P.get('action_types', {}).items():
            if t['class'] not in core['action_classes']:
                rep.err(f'{pid}: action type {name} has unknown class {t["class"]}')
    return rep


def main(argv):
    reports = [validate_profiles()]
    paths = argv[1:] or sorted(glob.glob(os.path.join(ROOT, 'examples', '*.json')))
    reports += [validate_bundle(p) for p in paths]
    for r in reports:
        r.show()
    return 1 if any(r.errors for r in reports) else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
