#!/usr/bin/env python3
"""Writes schema/*.json (JSON Schema draft 2020-12) from the record-type tables below.

The tables mirror SPEC.md section 5. Change both together, then run:  python3 tools/make_schemas.py
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'schema')
# Every schema's $id starts with this. It names the release tag, so an id never changes meaning.
BASE_URI = 'https://raw.githubusercontent.com/shitrus/competition-format-universal/v0.2.0/schema/'

S = {'type': 'string'}
I = {'type': 'integer'}
F = {'type': 'number'}
B = {'type': 'boolean'}
DATE = {'type': 'string', 'format': 'date'}
TS = {'type': 'string', 'format': 'date-time'}
def ref(name): return {'$ref': f'common.json#/$defs/{name}'}
def lst(item): return {'type': 'array', 'items': item}

COMMON = {
    '$schema': 'https://json-schema.org/draft/2020-12/schema',
    '$id': BASE_URI + 'common.json',
    'title': 'CFU 0.2 shared definitions',
    '$defs': {
        'slug': {'type': 'string', 'pattern': '^[a-z0-9][a-z0-9-]{0,63}$'},
        'event_id': {'type': 'string', 'pattern': '^E[0-9A-HJKMNP-TV-Z]{10}$'},
        'person_id': {'type': 'string', 'pattern': '^P[0-9A-HJKMNP-TV-Z]{9}$'},
        'team_id': {'type': 'string', 'pattern': '^T[0-9A-HJKMNP-TV-Z]{8}$'},
        'venue_id': {'type': 'string', 'pattern': '^V[0-9A-HJKMNP-TV-Z]{8}$'},
        'shared_id': {'type': 'string', 'pattern': '^(E[0-9A-HJKMNP-TV-Z]{10}|P[0-9A-HJKMNP-TV-Z]{9}|[TV][0-9A-HJKMNP-TV-Z]{8}|[a-z0-9][a-z0-9-]{0,63})$'},
        'segment_id': {'type': 'string', 'pattern': '^E[0-9A-HJKMNP-TV-Z]{10}(/[a-z-]+[0-9]+)+$'},
        'participant_id': {'type': 'string', 'pattern': '^E[0-9A-HJKMNP-TV-Z]{10}/p[0-9]+(\\.[0-9]+)?$'},
        'ioc': {'type': 'string', 'pattern': '^[A-Z]{3}$'},
        'season': {'type': 'string', 'pattern': '^[0-9]{4}(-[0-9]{2})?$'},
        'sha256': {'type': 'string', 'pattern': '^[0-9a-f]{64}$'},
        'gender': {'enum': ['men', 'women', 'mixed', 'open']},
        'detail': {
            'description': 'Typed key/value pairs allowed by the profile. Keys snake_case; x_<source>_ prefix for ungoverned keys.',
            'type': 'object',
            'propertyNames': {'pattern': '^[a-z][a-z0-9_]*$'},
            'additionalProperties': {'type': ['number', 'string', 'boolean']},
        },
        'event_kind': {'enum': ['season', 'edition', 'tournament', 'stage', 'phase', 'group', 'series', 'round', 'day',
                                'meeting', 'session', 'game', 'match', 'race', 'bout', 'heat']},
        'event_status': {'enum': ['scheduled', 'delayed', 'live', 'suspended', 'final', 'postponed', 'canceled',
                                  'abandoned', 'forfeited', 'superseded', 'unknown']},
        'phase': {'enum': ['preseason', 'regular', 'postseason', 'qualifying', 'group', 'knockout', 'classification',
                           'final', 'exhibition', 'all-star']},
        'result_status': {'enum': ['win', 'loss', 'draw', 'no-result', 'finished', 'dnf', 'dns', 'dsq', 'dnq', 'lapped',
                                   'cut', 'eliminated', 'retired', 'withdrawn', 'walkover', 'absent', 'void']},
        'value_kind': {'enum': ['score', 'time', 'distance', 'points', 'mass', 'count', 'none']},
        'better': {'enum': ['higher', 'lower']},
        'role': {'enum': ['competitor', 'player', 'coach', 'official', 'judge']},
        'action_class': {'enum': ['boundary', 'attempt', 'play', 'delivery', 'touch', 'rally', 'move', 'discipline',
                                  'personnel', 'stoppage', 'review', 'race', 'other']},
        'lineup': {'enum': ['starter', 'substitute', 'bench', 'dnp', 'inactive']},
        'team_kind': {'enum': ['organization', 'team', 'nation', 'pair', 'crew', 'selection']},
        'entity': {'enum': ['person', 'team', 'venue', 'competition', 'event']},
        'xw_method': {'enum': ['source-bridge', 'same-id-space', 'event-context', 'name-dob', 'name-team-season',
                               'name-only', 'manual']},
        'xw_status': {'enum': ['accepted', 'candidate', 'rejected']},
        'actor': {'type': 'object', 'required': ['role'], 'additionalProperties': False,
                  'properties': {'role': S, 'person_id': {'$ref': '#/$defs/person_id'}, 'team_id': {'$ref': '#/$defs/team_id'}}},
        'person_alias': {'type': 'object', 'required': ['name'], 'additionalProperties': False,
                         'properties': {'name': S, 'kind': {'enum': ['ring-name', 'birth-name', 'transliteration', 'nickname', 'handle']},
                                        'valid_from': DATE, 'valid_to': DATE}},
        'team_alias': {'type': 'object', 'required': ['name'], 'additionalProperties': False,
                       'properties': {'name': S, 'abbreviation': S, 'valid_from': {'$ref': '#/$defs/season'}, 'valid_to': {'$ref': '#/$defs/season'}}},
        'venue_alias': {'type': 'object', 'required': ['name'], 'additionalProperties': False,
                        'properties': {'name': S, 'valid_from': DATE, 'valid_to': DATE}},
        'base': {
            'description': 'Base columns carried by every record type (SPEC section 3).',
            'type': 'object',
            'required': ['source', 'data_version'],
            'properties': {
                'sport': {'$ref': '#/$defs/slug'}, 'competition': {'$ref': '#/$defs/slug'}, 'season': {'$ref': '#/$defs/season'},
                'date': DATE, 'gender': {'$ref': '#/$defs/gender'}, 'source': {'$ref': '#/$defs/slug'}, 'source_id': S,
                'data_version': {'type': 'integer', 'minimum': 1}, 'raw_sha256': {'$ref': '#/$defs/sha256'}, 'importer': S,
            },
        },
    },
}

c = lambda n: {'$ref': f'common.json#/$defs/{n}'}

# name: (description, required columns beyond base, properties)
TYPES = {
    'competition': ('A league, cup, tour or championship.', ['competition', 'name', 'kind', 'season_format'], {
        'competition': c('slug'), 'name': S, 'short_name': S,
        'kind': {'enum': ['league', 'cup', 'tour', 'championship', 'multi-sport', 'series', 'circuit', 'friendly']},
        'level': {'enum': ['professional', 'college', 'international', 'olympic', 'amateur']},
        'governing_body_id': c('team_id'), 'nation': c('ioc'), 'parent_competition': c('slug'),
        'season_format': {'enum': ['calendar-year', 'split-year']}, 'profile': c('slug'),
        'superseded_by': c('slug'), 'detail': c('detail')}),
    'event': ('Any node of the event tree: season, round, game, race, bout, heat …', ['event_id', 'kind', 'status', 'level'], {
        'event_id': c('event_id'), 'parent_event_id': c('event_id'), 'kind': c('event_kind'), 'name': S, 'discipline': S,
        'phase': c('phase'), 'round_label': S, 'round_number': I, 'start_time': TS, 'start_time_tbd': B, 'end_time': TS,
        'timezone': S, 'venue_id': c('venue_id'), 'neutral_site': B, 'status': c('event_status'), 'status_detail': S,
        'successor_event_id': c('event_id'), 'previous_start_times': lst(TS), 'medal_event': B,
        'attendance': {'type': 'integer', 'minimum': 0}, 'level': {'type': 'integer', 'minimum': 1, 'maximum': 4},
        'coverage': lst({'enum': ['loc', 'text', 'lineups', 'children']}), 'detail': c('detail')}),
    'segment': ('An ordered unit inside one event (quarter, innings, over, set, lap, leg, shooting stage, drive).',
                ['segment_id', 'event_id', 'kind', 'number'], {
        'segment_id': c('segment_id'), 'event_id': c('event_id'), 'kind': S, 'number': {'type': 'integer', 'minimum': 1},
        'label': S, 'parent_segment_id': c('segment_id'), 'slot': {'type': 'integer', 'minimum': 0}, 'extra': B,
        'start_clock_ms': I, 'end_clock_ms': I, 'start_time': TS, 'end_time': TS, 'detail': c('detail')}),
    'participant': ('A side or entrant, or a person attached to a side or to the event.', ['participant_id', 'event_id', 'slot', 'role'], {
        'participant_id': c('participant_id'), 'event_id': c('event_id'), 'slot': {'type': 'integer', 'minimum': 0},
        'side': {'enum': ['home', 'away', 'east', 'west', 'white', 'black', 'red', 'blue']}, 'role': c('role'),
        'parent_participant_id': c('participant_id'), 'team_id': c('team_id'), 'person_id': c('person_id'),
        'nation': c('ioc'), 'lineup': c('lineup'), 'position': S, 'jersey': S, 'bib': S, 'lane': I, 'seed': I,
        'start_order': I, 'leg': I, 'detail': c('detail')}),
    'result': ('An outcome for one participant in a whole event (segment_id empty) or in one segment.',
               ['event_id', 'participant_id', 'slot', 'status'], {
        'event_id': c('event_id'), 'segment_id': c('segment_id'), 'participant_id': c('participant_id'),
        'judge_participant_id': c('participant_id'),
        'slot': {'type': 'integer', 'minimum': 0}, 'team_id': c('team_id'), 'person_id': c('person_id'),
        'rank': {'type': 'integer', 'minimum': 1}, 'rank_tied': B, 'status': c('result_status'), 'score': I, 'value': F,
        'value_kind': c('value_kind'), 'better': c('better'), 'display': S, 'behind': F, 'method': S, 'award': S,
        'qualified': S, 'points_awarded': F, 'record_marks': lst(S), 'detail': c('detail')}),
    'action': ('One entry in an event\'s play log: play, ball, pitch, touch, shot, move, pit stop.', ['event_id', 'seq', 'type'], {
        'event_id': c('event_id'), 'seq': {'type': 'integer', 'minimum': 0}, 'parent_seq': {'type': 'integer', 'minimum': 0},
        'segment_id': c('segment_id'), 'period': I, 'clock_ms': I, 'elapsed_ms': I, 'wallclock': TS, 'type': S,
        'class': c('action_class'),
        'subtype': S, 'slot': {'type': 'integer', 'minimum': 0}, 'team_id': c('team_id'), 'person_id': c('person_id'),
        'person2_id': c('person_id'), 'actors': lst(c('actor')), 'outcome': S, 'points': I, 'score1': I, 'score2': I,
        'x': F, 'y': F, 'z': F, 'distance': F, 'duration_ms': I, 'speed': F, 'value': F, 'attempt': I, 'target': S,
        'text': S, 'detail': c('detail')}),
    'stat': ('A counted or measured number for a person or team in an event or segment (long format).',
             ['event_id', 'scope', 'stat', 'value'], {
        'event_id': c('event_id'), 'segment_id': c('segment_id'), 'participant_id': c('participant_id'),
        'scope': {'enum': ['person', 'team']}, 'person_id': c('person_id'), 'team_id': c('team_id'),
        'stat': {'type': 'string', 'pattern': '^[a-z0-9_]+(\\.[a-z0-9_]+)*$'}, 'value': F, 'detail': c('detail')}),
    'sample': ('One reading from one measured stream (car telemetry, player or ball tracking) at one moment.',
               ['event_id', 'stream'], {
        'event_id': c('event_id'), 'segment_id': c('segment_id'), 'participant_id': c('participant_id'),
        'slot': {'type': 'integer', 'minimum': 0}, 'team_id': c('team_id'), 'person_id': c('person_id'),
        'stream': c('slug'), 'wallclock': TS, 'elapsed_ms': I, 'x': F, 'y': F, 'z': F, 'speed': F,
        'channels': {'type': 'object', 'propertyNames': {'pattern': '^[a-z][a-z0-9_]*$'}, 'additionalProperties': F}}),
    'person': ('One human, across every sport, source and role.', ['person_id', 'name'], {
        'person_id': c('person_id'), 'name': S, 'given_name': S, 'family_name': S, 'name_local': S,
        'name_order': {'enum': ['given-first', 'family-first']}, 'sex': {'enum': ['F', 'M']}, 'birth_date': DATE,
        'birth_year': I, 'nationality': lst(c('ioc')), 'height_cm': F, 'superseded_by': c('person_id'),
        'aliases': lst(c('person_alias')), 'detail': c('detail')}),
    'team': ('An organization, a per-sport team, a nation, a pair, a crew or a selection.', ['team_id', 'kind', 'name'], {
        'team_id': c('team_id'), 'kind': c('team_kind'), 'parent_team_id': c('team_id'), 'name': S, 'short_name': S,
        'abbreviation': S, 'nation': c('ioc'), 'home_venue_id': c('venue_id'), 'founded_year': I, 'dissolved_year': I,
        'colors': lst({'type': 'string', 'pattern': '^[0-9a-fA-F]{6}$'}), 'superseded_by': c('team_id'),
        'aliases': lst(c('team_alias')), 'detail': c('detail')}),
    'venue': ('A place where events happen.', ['venue_id', 'name'], {
        'venue_id': c('venue_id'), 'name': S, 'city': S, 'region': S, 'country': c('ioc'), 'latitude': F, 'longitude': F,
        'timezone': S, 'surface': S, 'indoor': B, 'capacity': I, 'superseded_by': c('venue_id'),
        'aliases': lst(c('venue_alias')), 'detail': c('detail')}),
    'crosswalk': ('One source\'s id for an entity, linked to its shared id.', ['entity', 'shared_id', 'source_id', 'method', 'confidence', 'status'], {
        'entity': c('entity'), 'shared_id': c('shared_id'), 'name': S, 'method': c('xw_method'),
        'confidence': {'type': 'number', 'minimum': 0, 'maximum': 1}, 'status': c('xw_status'),
        'first_seen': DATE, 'last_seen': DATE, 'decided_by': S, 'detail': c('detail')}),
}

PLURAL = {'competition': 'competitions', 'event': 'events', 'segment': 'segments', 'participant': 'participants',
          'result': 'results', 'action': 'actions', 'stat': 'stats', 'sample': 'samples', 'person': 'persons', 'team': 'teams',
          'venue': 'venues', 'crosswalk': 'crosswalk'}


def write(name, doc):
    with open(os.path.join(OUT, name), 'w', encoding='utf-8', newline='\n') as f:
        json.dump(doc, f, indent=2, ensure_ascii=False)
        f.write('\n')


def main():
    os.makedirs(OUT, exist_ok=True)
    write('common.json', COMMON)
    for name, (desc, req, props) in TYPES.items():
        write(f'{name}.json', {
            '$schema': 'https://json-schema.org/draft/2020-12/schema',
            '$id': BASE_URI + f'{name}.json',
            'title': f'CFU 0.2 {name}',
            'description': desc + ' Every row also carries the base columns.',
            'type': 'object',
            'allOf': [{'$ref': 'common.json#/$defs/base'}],
            'required': req,
            'properties': props,
            'unevaluatedProperties': False,
        })
    write('bundle.json', {
        '$schema': 'https://json-schema.org/draft/2020-12/schema',
        '$id': BASE_URI + 'bundle.json',
        'title': 'CFU 0.2 bundle',
        'description': 'Everything about one event or season in one JSON object (SPEC 12.2).',
        'type': 'object',
        'required': ['cfu', 'profile'],
        'additionalProperties': False,
        'properties': {
            'cfu': {'const': '0.2'},
            'profile': c('slug'),
            'note': S,
            **{PLURAL[n]: {'type': 'array', 'items': {'$ref': f'{n}.json'}} for n in TYPES},
        },
    })
    n, sha = {'type': 'integer', 'minimum': 0}, {'type': 'string', 'pattern': '^[0-9a-f]{64}$'}
    path = {'type': 'string', 'pattern': '^[a-z0-9A-Z_-]+(/[a-z0-9A-Z_-]+)*\\.[a-z]+$'}
    nullable = {'type': ['string', 'null']}

    def obj(**props):
        return {'type': 'object', 'required': list(props), 'additionalProperties': False, 'properties': props}
    pkg = obj(
        cfu_package={'const': '0.1'}, cfu={'const': '0.2'}, id={'type': 'string', 'pattern': '^[a-z0-9-]+$'},
        version={'type': 'integer', 'minimum': 1}, created={'type': 'string', 'pattern': '^[0-9-]{10}T[0-9:]{8}Z$'},
        content_sha256=sha, name=S, sport={'type': 'string', 'pattern': '^[a-z0-9-]+$'},
        competition={'type': 'string', 'pattern': '^[a-z0-9-]+$'}, season={'type': 'string', 'pattern': '^[0-9]{4}(-[0-9]{2})?$'},
        gender=lst({'enum': ['men', 'women', 'mixed', 'open']}), first_date={'type': 'string', 'pattern': '^[0-9]{4}-[0-9]{2}-[0-9]{2}$'},
        last_date={'type': 'string', 'pattern': '^[0-9]{4}-[0-9]{2}-[0-9]{2}$'}, profile=S, profile_version=S,
        events={'type': 'object', 'additionalProperties': n}, levels={'type': 'object', 'propertyNames': {'enum': ['L1', 'L2', 'L3', 'L4']}, 'additionalProperties': n},
        tables=lst(obj(table={'enum': list(TYPES)}, path=path, rows=n, bytes=n, sha256=sha, key=lst(S), columns=lst(S))),
        files=lst(obj(path=path, bytes=n, sha256=sha)),
        sources=lst(obj(source=S, priority={'type': 'integer', 'minimum': 1}, rows={'type': 'object', 'propertyNames': {'enum': list(TYPES)}, 'additionalProperties': n})),
        omitted=lst(obj(what=S, rows=n, reason=S, sources=lst(S))))
    pkg['properties']['credits'] = lst(obj(source=S, name=S, url=nullable, licence=S, licence_url=nullable, credit_line=nullable))   # optional
    write('package.json', dict(pkg, **{'$schema': 'https://json-schema.org/draft/2020-12/schema', '$id': BASE_URI + 'package.json',
           'title': 'CFU package manifest 0.1', 'description': 'manifest.json of a CFU package (SPEC 12.3).'}))
    write('profile.json', {
        '$schema': 'https://json-schema.org/draft/2020-12/schema',
        '$id': BASE_URI + 'profile.json',
        'title': 'CFU 0.2 profile file',
        'description': 'Format of profiles/*.yaml (SPEC section 8). Profiles hold vocabulary, checks and documentation only.',
        'type': 'object',
        'required': ['cfu', 'id', 'version', 'extends', 'sports', 'shape'],
        'additionalProperties': False,
        'properties': {
            'cfu': {'const': '0.2'}, 'id': c('slug'), 'version': {'type': 'string', 'pattern': '^[0-9]+\\.[0-9]+\\.[0-9]+$'},
            'extends': {'anyOf': [c('slug'), {'type': 'null'}]}, 'sports': lst(c('slug')), 'shape': S,
            'event_kinds': lst(c('event_kind')), 'phases': lst(c('phase')), 'event_statuses': lst(c('event_status')),
            'disciplines': lst(S),
            'segment_kinds': {'type': 'object', 'additionalProperties': {'type': 'object', 'properties': {
                'top_level': B, 'extra': B, 'label': S, 'parent': S, 'regulation_ms': I, 'note': S}, 'additionalProperties': False}},
            'clock': {'type': 'object', 'properties': {'direction': {'enum': ['down', 'up', 'none']}}, 'additionalProperties': False},
            'units': {'type': 'object', 'properties': {'distance': {'enum': ['m', 'yd', 'ft']}, 'speed': {'enum': ['kmh', 'mph']},
                                                       'coordinates': S}, 'additionalProperties': False},
            'result': {'type': 'object', 'properties': {
                'value_kind': c('value_kind'), 'better': c('better'), 'statuses': lst(c('result_status')),
                'value_kinds': lst(c('value_kind')), 'methods': lst(S), 'awards': lst(S), 'record_marks': lst(S),
                'qualified_marks': lst(S)}, 'additionalProperties': False},
            'participant': {'type': 'object', 'properties': {
                'roles': lst(c('role')), 'lineup': lst(c('lineup')), 'positions': lst(S),
                'detail': {'$ref': '#/$defs/keys'}}, 'additionalProperties': False},
            'action_classes': lst(S),
            'action_types': {'type': 'object', 'additionalProperties': {'$ref': '#/$defs/action_type'}},
            'sample_streams': {'type': 'object', 'additionalProperties': {'type': 'object', 'additionalProperties': False, 'properties': {
                'frame': S, 'rate_hz': F, 'note': S, 'channels': {'type': 'object', 'additionalProperties': {
                    'type': 'object', 'additionalProperties': False, 'properties': {'unit': S, 'description': S}}}}}},
            'detail_keys': {'type': 'object', 'additionalProperties': {'$ref': '#/$defs/keys'}},
            'stats': lst({'type': 'object', 'required': ['name', 'scope', 'unit'], 'additionalProperties': False, 'properties': {
                'name': {'type': 'string', 'pattern': '^[a-z0-9_]+(\\.[a-z0-9_]+)*$'}, 'scope': lst({'enum': ['person', 'team']}),
                'unit': S, 'better': c('better'), 'summable': B, 'derived': B, 'model': S, 'description': S}}),
            'check_definitions': {'type': 'object', 'additionalProperties': S},
            'checks': lst(S),
            'sources': {'type': 'object', 'additionalProperties': {'enum': ['L1', 'L2', 'L3', 'L4']}},
        },
        '$defs': {
            'keys': {'type': 'object', 'additionalProperties': {'type': 'object', 'required': ['type'], 'additionalProperties': False,
                     'properties': {'type': {'enum': ['int', 'float', 'string', 'bool']}, 'unit': S, 'description': S}}},
            'action_type': {'type': 'object', 'required': ['class'], 'additionalProperties': False, 'properties': {
                'class': c('action_class'),
                'subtypes': lst(S), 'outcomes': lst(S), 'person_id': S, 'person2_id': S, 'actor_roles': lst(S),
                'value': S, 'note': S, 'detail': {'$ref': '#/$defs/keys'}}},
        },
    })
    print('wrote', len(TYPES) + 4, 'schema files to', os.path.normpath(OUT))


if __name__ == '__main__':
    main()
