"""Guard seam tests: intercepted attempts, reset scope and unknown evidence."""
import unittest
from types import SimpleNamespace
from green_task.guard import RolloutGuard, ForbiddenWrite


class GuardTests(unittest.TestCase):
    def guard(self):
        guard = RolloutGuard.__new__(RolloutGuard)
        guard.env = SimpleNamespace(num_envs=2)
        guard.native_probe = None
        guard.allowed, guard.coverage, guard.restorations, guard.wrappers = None, [], [], []
        guard.violations = [[], []]
        return guard

    def test_pose_write_rejected_before_mutation_and_scoped_reset(self):
        guard, writes = self.guard(), []
        owner = SimpleNamespace(write=lambda value, env_ids=None: writes.append(value))
        guard._wrap(owner, 'write', owner.write, high_level=True)
        with self.assertRaises(ForbiddenWrite):
            owner.write('teleport', env_ids=[0])
        self.assertEqual(writes, [])
        self.assertTrue(guard(None)[0]['forbidden_motion'])
        self.assertIsNone(guard(None)[1]['forbidden_motion'])
        with guard.setup([0]):
            owner.write('reset', env_ids=[0])
            with self.assertRaises(ForbiddenWrite):
                owner.write('other env', env_ids=[1])
        guard.reset([0])
        self.assertEqual(writes, ['reset'])
        self.assertIsNone(guard(None)[0]['forbidden_motion'])
        self.assertTrue(guard(None)[1]['forbidden_motion'])
        self.assertTrue(all(v is None for v in guard(None)[0]['released'].values()))
