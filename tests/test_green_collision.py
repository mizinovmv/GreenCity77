"""Conservative geometry seam fixtures, never native cooking validation."""
from copy import deepcopy
from types import SimpleNamespace
import unittest
from green_probe.collision import CombinedGeometry
from green_task.contacts import GeometricHandSeparation
from green_task.observations import TOOL_PACKAGES


class CollisionTests(unittest.TestCase):
    def test_native_envelope_can_veto_visual_separation_without_accumulating_reads(self):
        def box(lo,hi):
            return dict(min_C=[lo]*3,max_C=[hi]*3,link_bounds_C=[([lo]*3,[hi]*3)])
        visual = {'hands':[box(0.,1.)],**{p:[box(2.,3.)] for p in TOOL_PACKAGES.values()}}
        native = {'hands':[box(1.9,2.2)],**{p:[box(2.,3.)] for p in TOOL_PACKAGES.values()}}
        combined = CombinedGeometry(SimpleNamespace(sample=lambda:deepcopy(visual)),SimpleNamespace(sample=lambda:deepcopy(native)))
        result = GeometricHandSeparation(combined)(SimpleNamespace(num_envs=1))
        self.assertTrue(all(v is False for v in result[0].values()))
        self.assertEqual(combined.sample(),combined.sample())
        self.assertEqual(len(combined.sample()['hands'][0]['link_bounds_C']),2)
