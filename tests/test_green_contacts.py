"""Contact evidence seam: contact identity, transient touch and substep persistence."""
import unittest
from green_task.contacts import ContactWindow


class ContactTests(unittest.TestCase):
    def test_opposing_contacts_and_touch_then_release_are_not_zero_contacts(self):
        window = ContactWindow()
        window.event('left_finger', 'mallet')
        window.event('right_finger', 'mallet')
        window.substep()
        window.event('left_finger', 'mallet', lost=True)
        count, pairs = window.consume()
        self.assertEqual(count, 1)
        self.assertEqual(len(pairs), 2)
        window.substep()
        _, next_pairs = window.consume()
        self.assertEqual(next_pairs, {frozenset(('right_finger', 'mallet'))})

    def test_selected_reset_preserves_other_environment_contacts(self):
        window = ContactWindow()
        window.event('env0_hand', 'env0_tool')
        window.event('env1_hand', 'env1_tool')
        window.reset({'env0_hand', 'env0_tool'})
        window.substep()
        _, pairs = window.consume()
        self.assertEqual(pairs, {frozenset(('env1_hand', 'env1_tool'))})

    def test_full_hand_link_bounds_overlap_prevents_release_separation(self):
        from types import SimpleNamespace
        from green_task.contacts import GeometricHandSeparation
        from green_task.observations import TOOL_PACKAGES
        boxes = {'hands': [dict(link_bounds_C=[([-.1, -.1, 0.], [.1, .1, .1])])]}
        for p in TOOL_PACKAGES.values():
            boxes[p] = [dict(min_C=[.2, -.1, 0.], max_C=[.3, .1, .1])]
        separator = GeometricHandSeparation(SimpleNamespace(sample=lambda: boxes))
        self.assertTrue(all(separator(SimpleNamespace(num_envs=1))[0].values()))
        boxes['hands'][0]['link_bounds_C'].append(([.25, 0., 0.], [.4, .2, .2]))
        self.assertFalse(any(separator(SimpleNamespace(num_envs=1))[0].values()))
