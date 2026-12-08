import copy
import json
import tempfile
import unittest
from pathlib import Path

from green_diagnostic import license_registry as lr

SHA = 'a' * 64


def record(**changes):
    row = dict(id='ok', category='asset', name='Asset', holder='Owner', source='https://example.org/a', version='1',
               sha256=SHA, license='MIT', terms_url='https://example.org/l', commercial='allowed',
               scopes=['internal-simulation'], obligations=[], derived_from=[], checked_at='2026-11-22', check_result='pass')
    row.update(changes)
    return row


def refuse(row, scope='internal-simulation', measured=None, others=()):
    return lr.check_record(row['id'], {item['id']: item for item in (row, *others)}, scope, measured)


class AdmissionTest(unittest.TestCase):
    def test_measure_uses_selected_runtime_package_metadata(self):
        with tempfile.TemporaryDirectory() as runtime:
            site = Path(runtime, '.venv/lib/python3.11/site-packages')
            metadata = site / 'example-2.0.dist-info'
            metadata.mkdir(parents=True)
            (metadata / 'METADATA').write_text('Name: example\nVersion: 2.0\n')
            (site / 'LICENSE').write_text('license')
            registry = {'records': [record(path='{site}/LICENSE', package='example')]}
            self.assertEqual(lr.measure(registry, runtime)['ok']['version'], '2.0')
            registry['records'][0]['package'] = 'pip'
            self.assertIsNone(lr.measure(registry, runtime)['ok']['version'])

    def test_control_list(self):
        self.assertEqual(refuse(record(), measured={'ok': {'sha256': SHA, 'version': '1'}}), [])
        self.assertIn('banned_source', refuse(record(id='amass-cmu', name='AMASS')))
        self.assertIn('banned_source', refuse(record(id='motion', source='https://github.com/ubisoft/LAFAN1')))
        self.assertIn('commercial_not_permitted', refuse(record(commercial='unknown', license='unknown')))
        self.assertIn('hash_mismatch', refuse(record(), measured={'ok': {'sha256': 'b' * 64}}))

    def test_banned_names_do_not_match_ordinary_words(self):
        self.assertFalse(lr.banned('total mass', 'amassed', 'agtable', 'lafantastic'))
        for name in ('GTA', 'gta_6', 'GTA V map', 'Grand Theft Auto'):
            self.assertTrue(lr.banned(name), name)

    def test_every_missing_field_refuses(self):
        for field in lr.REQUIRED:
            row = record()
            row[field] = None if field != 'id' else row[field]
            if field != 'id':
                self.assertIn(f'missing:{field}', refuse(row), field)

    def test_version_missing_measurement_and_unknown_record(self):
        self.assertIn('version_mismatch', refuse(record(), measured={'ok': {'sha256': SHA, 'version': '2'}}))
        self.assertIn('not_measured', refuse(record(), measured={}))
        self.assertEqual(lr.check_record('nope', {}, 'internal-simulation'), ['no_record'])

    def test_conditional_terms_are_limited_to_their_scope(self):
        row = record(commercial='conditional')
        self.assertEqual(refuse(row), [])
        self.assertIn('scope_not_permitted', refuse(row, 'distribution'))

    def test_attribution_must_exist_before_distribution(self):
        duty = {'type': 'attribution', 'scopes': ['distribution'], 'fulfilled_by': None}
        row = record(scopes=['internal-simulation', 'distribution'], obligations=[duty])
        self.assertEqual(refuse(row), [])
        self.assertIn('unmet_obligation:attribution', refuse(row, 'distribution'))
        with tempfile.TemporaryDirectory() as root:
            Path(root, 'NOTICE').write_text('notice')
            done = copy.deepcopy(row)
            done['obligations'][0]['fulfilled_by'] = 'NOTICE'
            self.assertEqual(lr.check_record('ok', {'ok': done}, 'distribution', root=root), [])

    def test_derivative_inherits_refusal_and_cycles_fail(self):
        parent = record(id='parent', commercial='denied')
        self.assertIn('derived_from_refused:parent', refuse(record(derived_from=['parent']), others=[parent]))
        first, second = record(id='a', derived_from=['b']), record(id='b', derived_from=['a'])
        self.assertTrue(lr.check_record('a', {'a': first, 'b': second}, 'internal-simulation'))


class SceneTest(unittest.TestCase):
    item = dict(id='curb', path='city/curb.usda', origin='original', author='team', source='scripts/build_city.py')
    review = dict(reviewer='owner', date='2026-11-22', result='pass')

    def scene(self, **item):
        return dict(items=[{**self.item, **item}], visual_review=self.review)

    def test_original_scene_passes_only_with_visual_review(self):
        self.assertFalse(any(lr.check_scene(self.scene(), {}, 'internal-simulation').values()))
        result = lr.check_scene(dict(items=[self.item]), {}, 'internal-simulation')
        self.assertEqual(result['visual_review'], ['visual_review_missing'])

    def test_game_material_and_unknown_origin_are_refused(self):
        self.assertIn('banned_source', lr.check_scene(self.scene(path='maps/gta6/block.usd'), {}, 'x')['curb'])
        self.assertIn('unknown_origin', lr.check_scene(self.scene(origin='web'), {}, 'x')['curb'])
        self.assertEqual(lr.check_scene(dict(visual_review=self.review), {}, 'x')['items'], ['empty_scene'])


class RegistryFileTest(unittest.TestCase):
    registry = json.loads(lr.REGISTRY_PATH.read_text())

    def test_first_increment_is_admitted_for_internal_simulation_only(self):
        self.assertFalse(any(lr.check_increment(self.registry, 'green-walk-v1').values()))
        refused = lr.check_increment(self.registry, 'green-walk-v1', 'distribution')
        self.assertIn('scope_not_permitted', refused['isaac-sim'])
        self.assertIn('unmet_obligation:attribution', refused['green-wbc-weights'])

    def test_unreviewed_sample_assets_stay_outside(self):
        self.assertNotIn('isaac-smoke-assets', self.registry['increments']['green-walk-v1']['artifacts'])
        records = {row['id']: row for row in self.registry['records']}
        self.assertTrue(lr.check_record('isaac-smoke-assets', records, 'internal-simulation'))

    def test_tree_digest_ignores_timestamps_and_sees_content(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root, 'a.txt')
            path.write_text('one')
            first = lr.tree_sha256(root)
            path.touch()
            self.assertEqual(lr.tree_sha256(root), first)
            path.write_text('two')
            self.assertNotEqual(lr.tree_sha256(root), first)


if __name__ == '__main__':
    unittest.main()
