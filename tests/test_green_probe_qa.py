"""Independent AC regressions: synthetic windows do not establish physical success."""
from copy import deepcopy
from types import SimpleNamespace
import unittest

from green_probe.assess import transitions
from green_task.contacts import ContactWindow, NativeContactEvidence, GeometricHandSeparation
from green_task.observations import TOOL_PACKAGES


class IndependentAcceptanceTests(unittest.TestCase):
    def history(self):
        return [dict(step=s, finite=True, upright=[True, True], no_robot_support=[True, True],
            evidence=[dict(forbidden_motion=False, released={'tool': s != 0}) for _ in range(2)],
            transmitted_contact=[{'tool': s == 0} for _ in range(2)],
            contacts=[dict(substeps=33, errors=[], hand_tool_contact={'tool': s == 0}) for _ in range(2)])
            for s in range(17)]

    def test_release_dwell_is_per_environment_and_repeated_reads_add_nothing(self):
        rows = self.history()
        rows[-1]['evidence'][0]['released']['tool'] = False
        before = deepcopy(rows)
        self.assertEqual(transitions(rows, ['tool']), [{'tool': False}, {'tool': True}])
        for _ in range(10):
            self.assertEqual(transitions(rows, ['tool']), [{'tool': False}, {'tool': True}])
        self.assertEqual(rows, before)
        self.assertEqual(transitions(rows[:16] + [rows[15]] * 40, ['tool']), [{'tool': False}] * 2)

    def test_incomplete_or_invalid_window_cannot_reuse_earlier_touch(self):
        for field in ('coverage', 'decode', 'motion', 'nonfinite', 'upright', 'support', 'unknown'):
            rows = self.history()
            r = rows[1]
            if field == 'coverage':
                r['contacts'][0]['substeps'] = 32
            elif field == 'decode':
                r['contacts'][0]['errors'] = ['decode_failed']
            elif field == 'motion':
                r['evidence'][0]['forbidden_motion'] = True
            elif field == 'nonfinite':
                r['finite'] = False
            elif field == 'upright':
                r['upright'][0] = False
            elif field == 'support':
                r['no_robot_support'][0] = False
            else:
                r['evidence'][0]['released']['tool'] = None
            with self.subTest(field=field):
                self.assertFalse(transitions(rows, ['tool'])[0]['tool'])
                if field != 'nonfinite':
                    self.assertTrue(transitions(rows, ['tool'])[1]['tool'])

    def test_skipped_window_breaks_release_dwell(self):
        rows = self.history()
        del rows[5]
        self.assertEqual(transitions(rows, ['tool']), [{'tool': False}] * 2)

    def test_selected_native_contact_reset_preserves_survivor_and_clock(self):
        probe = object.__new__(NativeContactEvidence)
        probe.window = ContactWindow()
        probe.hands = {0: {'h0'}, 1: {'h1'}}
        probe.tools = {0: {'tool': {'t0'}}, 1: {'tool': {'t1'}}}
        probe.window.event('h0', 't0')
        probe.window.event('h1', 't1')
        for _ in range(33):
            probe.window.substep()
        probe.reset([0])
        survivor = {frozenset(('h1', 't1'))}
        self.assertEqual(probe.window.active, survivor)
        self.assertEqual(probe.window.consume(), (33, survivor))
        self.assertEqual(probe.window.consume(), (0, set()))
        self.assertEqual(probe.window.active, survivor)
        probe.window.substep()
        self.assertEqual(probe.window.consume(), (1, survivor))

    def test_one_near_descendant_or_nonfinite_geometry_vetoes_release_only_locally(self):
        packages = list(TOOL_PACKAGES.values())
        def box(low, high, bounds=None):
            return dict(min_C=low, max_C=high, link_bounds_C=bounds or [(low, high)])
        far = ([2., 2., 2.], [3., 3., 3.])
        near = ([.001, .001, .001], [.1, .1, .1])
        geometry = {'hands': [box(*far, bounds=[far, near]), box(*far)]}
        geometry.update({p: [box([0., 0., 0.], [.1, .1, .1]) for _ in range(2)] for p in packages})
        separator = GeometricHandSeparation(SimpleNamespace(sample=lambda: deepcopy(geometry)))
        self.assertEqual(separator(SimpleNamespace(num_envs=2)), {
            0: dict.fromkeys(packages, False), 1: dict.fromkeys(packages, True)})
        geometry['hands'][0]['link_bounds_C'] = [far, ([float('nan')] * 3, [.1] * 3)]
        result = separator(SimpleNamespace(num_envs=2))
        self.assertEqual(result[0], dict.fromkeys(packages, None))
        self.assertEqual(result[1], dict.fromkeys(packages, True))
