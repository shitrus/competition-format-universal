"""Checks the validator does not make: the rules for examples, and SPEC.md in step with them.

    python3 -m unittest discover tests
"""
import copy
import glob
import json
import os
import re
import sys
import tempfile
import unittest

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import validate  # noqa: E402


def example(name):
    return validate.read_json(os.path.join(ROOT, 'examples', name + '.json'))


def section(number):
    """The text of one numbered section of SPEC.md."""
    with open(os.path.join(ROOT, 'SPEC.md'), encoding='utf-8') as f:
        return re.search(rf'^### {re.escape(number)} .*?(?=^##|\Z)', f.read(), re.M | re.S).group(0)


def table(text):
    """The cells of the first table in a section, without its two heading lines."""
    lines = [x for x in text.splitlines() if x.startswith('|')][2:]
    return [[c.strip().replace('`', '') for c in x.strip().strip('|').split('|')] for x in lines]


class Rules(unittest.TestCase):
    """CONTRIBUTING.md, 'Rules for examples'."""

    def test_rows_are_marked_as_demo(self):
        paths = glob.glob(os.path.join(ROOT, 'examples', '*.json'))
        self.assertTrue(paths)
        for path in paths:
            bundle = validate.read_json(path)
            for record, rows in bundle.items():
                if not isinstance(rows, list):
                    continue
                for row in rows:
                    with self.subTest(file=os.path.basename(path), record=record):
                        self.assertIn(row.get('source', 'demo'), ('demo', 'cfu'))
                        self.assertRegex(row.get('date', '2030-01-01'), r'^203[01]-')
                        self.assertRegex(row.get('wallclock', '2030-'), r'^203[01]-')
                        for key, value in row.items():
                            if key.endswith('_id') and key != 'source_id' and value:
                                self.assertIn('DEM0', value, key)


class SpecTables(unittest.TestCase):
    def test_volleyball_rally(self):
        want = []
        for a in example('volleyball-rally')['actions']:
            score = f"{a['score1']}–{a['score2']}" if 'score1' in a else ''
            want.append([str(a['seq']), str(a.get('parent_seq', '')), a['type'], a['class'], str(a['slot']),
                         a.get('outcome', ''), score])
        self.assertEqual(table(section('10.3')), want)

    def test_biathlon_stages(self):
        want = []
        for r in example('biathlon-shooting-stage')['results']:
            if 'shooting' in r.get('segment_id', ''):
                want.append([r['participant_id'].split('/')[1], '…/' + r['segment_id'].split('/', 1)[1], r['value_kind'],
                             str(r['value']), r['display'], f"spares_used={r['detail']['spares_used']}"])
        self.assertEqual(table(section('10.4')), want)

    def test_diving_marks(self):
        bundle = example('diving-judges')
        seats = {p['participant_id']: p.get('position') for p in bundle['participants']}
        want = [[seats[r['judge_participant_id']], str(r['value']), 'yes' if r['detail']['counted'] else 'no']
                for r in bundle['results'] if r.get('judge_participant_id')]
        self.assertEqual(table(section('10.8')), want)

    def test_lap(self):
        lap = next(r for r in example('motorsport-lap')['results'] if r.get('segment_id'))
        text = section('10.7')
        for part in ('…/' + lap['segment_id'].split('/')[1], f"{lap['value']} ms", lap['display']):
            self.assertIn(part, text)


class Sums(unittest.TestCase):
    def test_dive_score(self):
        rows = [r for r in example('diving-judges')['results'] if r.get('segment_id')]
        dive = next(r for r in rows if not r.get('judge_participant_id'))
        marks = [r for r in rows if r.get('judge_participant_id')]
        counted = sorted(r['value'] for r in marks if r['detail']['counted'])
        self.assertEqual(counted, sorted(r['value'] for r in marks)[2:-2])
        self.assertAlmostEqual(sum(counted) * dive['detail']['difficulty'], dive['value'])

    def test_lap_sectors(self):
        lap = next(r for r in example('motorsport-lap')['results'] if r.get('segment_id'))
        self.assertEqual(sum(lap['detail'][f'sector{n}_ms'] for n in (1, 2, 3)), lap['value'])

    def test_rally_is_won_by_the_blocking_side(self):
        rally, *touches = example('volleyball-rally')['actions']
        self.assertTrue(all(t['parent_seq'] == rally['seq'] for t in touches))
        self.assertEqual((touches[-1]['outcome'], touches[-1]['slot']), ('kill', rally['slot']))


class Validator(unittest.TestCase):
    def errors(self, bundle):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, 'bundle.json')
            with open(path, 'w', encoding='utf-8') as f:
                json.dump(bundle, f)
            return validate.validate_bundle(path).errors

    def test_accepts_the_example_and_rejects_broken_ones(self):
        good = example('volleyball-rally')
        self.assertEqual(self.errors(good), [])
        for key, value in (('outcome', 'ace'), ('type', 'dribble'), ('parent_seq', 999)):
            bad = copy.deepcopy(good)
            bad['actions'][-1][key] = value
            with self.subTest(key=key):
                self.assertTrue(self.errors(bad))


if __name__ == '__main__':
    unittest.main()
