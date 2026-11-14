"""Numerical controller seam; synthetic observations are never physical evidence."""
import unittest
import torch
from green_probe.controller import make_controller


class ControllerTests(unittest.TestCase):
    def test_passive_diagnostic_keeps_mimic_and_other_drives(self):
        from types import SimpleNamespace as NS
        import xml.etree.ElementTree as ET
        from green_probe.controller import configure_drives
        drives = {n: NS(stiffness=kp, damping=kd) for n,kp,kd in
            [('left_index_proximal_joint',20.,1.), ('left_index_intermediate_joint',0.,0.), ('left_hip_pitch_joint',1.,1.)]}
        root = ET.fromstring('<robot><joint name="left_index_intermediate_joint"><mimic joint="left_index_proximal_joint" multiplier="1.06399"/></joint></robot>')
        obj = NS(scene_config=NS(robot=NS(actuators=drives)), source=root)
        values = configure_drives(obj, passive_finger_leaders=True)
        self.assertEqual(values['left_index_proximal_joint'], [0.,1.,0.,0.])
        self.assertEqual(values['left_index_intermediate_joint'], [.2,1.06399,0.,0.])
        self.assertEqual(values['left_hip_pitch_joint'], [120.,6.,1000.,60.])

    def test_bounded_targets_and_no_environment_capability(self):
        port = make_controller(['left_shoulder_pitch_joint', 'left_index_joint'],
                               torch.tensor([-2., 0.]), torch.tensor([1., 1.5]),
                               torch.tensor([0., 0.]))
        self.assertTrue(torch.allclose(port.targets(torch.tensor([[1., 0., 0., 0., 0.]])), torch.tensor([[0., 0.]])))
        self.assertTrue(torch.allclose(port.targets(torch.tensor([[0., 1., 0., 0., 0.]])), torch.tensor([[-.4, .05]])))
        self.assertTrue(torch.allclose(port.targets(torch.tensor([[0., 0., 1., 0., 0.]])), torch.tensor([[-.6, .05]])))
        with self.assertRaises(AssertionError):
            port.targets(torch.tensor([[0., 9., 0., 0., 0.]]))
        with self.assertRaises(AssertionError):
            port.targets(torch.tensor([[float('nan'), 0., 0., 0., 0.]]))

    def test_diagnostic_requires_contact_before_continuous_release(self):
        from green_probe.assess import transitions
        def row(step, contact=False, release=True, upright=True):
            return dict(step=step, time=(step+1)*.033, finite=True, upright=[upright],no_robot_support=[True],
                evidence=[dict(forbidden_motion=False, released={'mallet': release})], transmitted_contact=[{'mallet':contact}],
                contacts=[dict(hand_tool_contact={'mallet': contact}, substeps=33, errors=[])])
        self.assertFalse(transitions([row(i) for i in range(20)], ['mallet'])[0]['mallet'])
        history = [row(0, True, False)] + [row(i) for i in range(1, 17)]
        self.assertTrue(transitions(history, ['mallet'])[0]['mallet'])
        self.assertFalse(transitions(history[:15] + [history[14]]*20, ['mallet'])[0]['mallet'])
        self.assertFalse(transitions(history[:8]+[row(8, release=None)]+history[9:], ['mallet'])[0]['mallet'])
        self.assertFalse(transitions(history[:-1]+[row(16, upright=False)], ['mallet'])[0]['mallet'])
        proximity = [dict(r, transmitted_contact=[{'mallet':False}]) for r in history]
        self.assertFalse(transitions(proximity, ['mallet'])[0]['mallet'])
        support = [dict(r,no_robot_support=[False]) for r in history]
        self.assertFalse(transitions(support, ['mallet'])[0]['mallet'])

    def test_balance_feedback_is_bounded_joint_target(self):
        port = make_controller(['left_ankle_pitch_joint'], torch.tensor([-1.221]),
                               torch.tensor([.872]), torch.tensor([-.35]))
        self.assertTrue(torch.allclose(port.targets(torch.tensor([[1.,0.,0.,-.1,-.2]])), torch.tensor([[-.46]])))
        with self.assertRaises(AssertionError):
            port.targets(torch.tensor([[1.,0.,0.,-1.,-3.]]))

    def test_contact_reset_preserves_neighbor_pairs_and_clock(self):
        from green_task.contacts import ContactWindow
        window = ContactWindow()
        window.event('env0/hand', 'env0/mallet')
        window.event('env1/hand', 'env1/pliers')
        window.substep()
        window.substep()
        window.reset({'env0/hand', 'env0/mallet'})
        steps, pairs = window.consume()
        self.assertEqual(steps, 2)
        self.assertEqual(pairs, {frozenset(('env1/hand', 'env1/pliers'))})

    def test_unplanned_tool_contact_stops_current_approach(self):
        from green_probe.controller import contact_stops
        self.assertEqual(contact_stops([
            {'hand_tool_contact': {'mallet': True, 'pliers': False}},
            {'hand_tool_contact': {'mallet': False, 'pliers': False}},
        ]), [True, False])
