"""Numerical feasibility fixtures, not physics evidence or hardware ratings."""
import unittest
import xml.etree.ElementTree as ET
from green_probe.limits import feasible_leader_limits


def source(rows):
    root = ET.Element('robot')
    for name, lo, hi, parent, a, b in rows:
        joint = ET.SubElement(root, 'joint', name=name, type='revolute')
        ET.SubElement(joint, 'limit', lower=str(lo), upper=str(hi))
        if parent:
            ET.SubElement(joint, 'mimic', joint=parent, multiplier=str(a), offset=str(b))
    return root


class FeasibilityTests(unittest.TestCase):
    def test_green_thumb_and_finger_followers_narrow_leader_commands(self):
        limits = feasible_leader_limits(source([
            ('thumb',0,.5,None,1,0), ('intermediate',0,.8,'thumb',1.334,0),
            ('distal',0,.4,'thumb',.89778,0), ('finger',0,1.7,None,1,0),
            ('finger_end',-.04545,1.56,'finger',1.06399,-.04545)]))
        self.assertAlmostEqual(limits['thumb'][1], .44554345162511977)
        self.assertAlmostEqual(limits['finger'][1], 1.5088957602984991)
        self.assertLess(limits['thumb'][1], .5)

    def test_all_recursive_descendants_and_negative_multiplier_are_intersected(self):
        limits = feasible_leader_limits(source([
            ('root',0,10,None,1,0), ('middle',-10,19,'root',2,1),
            ('end',-1,1,'middle',-.5,2), ('other',0,.5,'root',.2,.1)]))
        self.assertEqual(limits, {'root': (.5, 2.)})

    def test_cycles_empty_intersections_and_impossible_constants_fail_closed(self):
        for rows in [[('a',0,1,'b',1,0),('b',0,1,'a',1,0)],
                     [('a',0,1,None,1,0),('b',2,3,'a',1,0)],
                     [('a',0,1,None,1,0),('b',0,1,'a',0,2)]]:
            with self.assertRaises(ValueError):
                feasible_leader_limits(source(rows))
