"""Geometric/source checks; these do not validate PhysX cooking or contacts."""
import tempfile
import unittest
from pathlib import Path

from scripts.factory_assets import basket_boxes, factory_boxes, prepare


def contains(box, point):
    _, center, size = box
    return all(abs(p - c) <= s / 2 for p, c, s in zip(point, center, size))


class FactoryGeometryTests(unittest.TestCase):
    def test_basket_has_floor_walls_and_clear_vertical_opening(self):
        boxes = basket_boxes()
        for point in [(0, 0, .01), (.265, 0, .12), (-.265, 0, .12),
                      (0, .24, .12), (0, -.24, .12)]:
            self.assertTrue(any(contains(b, point) for b in boxes))
        # A 40 x 35 cm load can enter from above without crossing a lid.
        for z in [.03, .12, .23, .4]:
            for x in [-.20, 0, .20]:
                for y in [-.175, 0, .175]:
                    self.assertFalse(any(contains(b, (x, y, z)) for b in boxes))

    def test_ten_metre_route_has_body_clearance_and_clone_gap(self):
        boxes = factory_boxes()
        for step in range(101):
            for y in [-.4, 0, .4]:
                for z in [.1, .9, 1.8]:
                    self.assertFalse(any(contains(b, (step / 10, y, z)) for b in boxes))
        # Every fixture fits a 16 m clone cell with a positive margin.
        for _, center, size in boxes:
            self.assertGreater(center[0] - size[0] / 2, -2)
            self.assertLess(center[0] + size[0] / 2, 14)
            self.assertLess(abs(center[1]) + size[1] / 2, 3)

    def test_corrupt_download_is_rejected_before_asset_is_published(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, 'SHA256'):
                prepare(Path(directory), fetch=lambda _: b'corrupt')
            self.assertFalse((Path(directory) / 'adjustable_wrench.usda').exists())


if __name__ == '__main__':
    unittest.main()
