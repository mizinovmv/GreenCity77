"""Conservative geometry seam fixtures, never native cooking validation."""
from copy import deepcopy
from types import SimpleNamespace
import unittest
from green_probe.collision import CombinedGeometry
from green_task.contacts import GeometricHandSeparation
from green_task.observations import TOOL_PACKAGES


class CollisionTests(unittest.TestCase):
    def test_planning_vertex_is_lowest_in_native_world_frame(self):
        import torch
        from green_probe.collision import lowest_left_contact
        poses = torch.tensor([[[10.,0.,1.,0.,0.,0.,1.], [10.,0.,1.,0.,2**-.5,0.,2**-.5]]]*2)
        robot = SimpleNamespace(body_names=['left_hand_base_link','left_thumb_distal'],data=SimpleNamespace(body_link_pose_w=poses))
        cooked = SimpleNamespace(env=SimpleNamespace(scene={'robot':robot},device='cpu'),audit={
            '/Robot/base':dict(body='left_hand_base_link',hull_points_body_m=[[0.,0.,-.1]]),
            '/Robot/thumb':dict(body='left_thumb_distal',hull_points_body_m=[[.2,0.,0.],[.1,0.,0.]])})
        index,point = lowest_left_contact(cooked)
        self.assertEqual(index,1)
        self.assertTrue(torch.allclose(point,torch.tensor([.2,0.,0.])))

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
