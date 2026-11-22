import math

import pytest

from green_city.terrain import load_terrain, terrain_boxes


def test_lane_geometry_and_training_origins():
    spec = load_terrain()
    boxes = list(terrain_boxes(spec, (0, 0)))
    city = list(terrain_boxes(spec, spec['city_origin_xy']))
    for (name, size, pos, rot), (city_name, city_size, center, orientation) in zip(boxes, city, strict=True):
        assert (name, size, rot) == (city_name, city_size, orientation)
        assert center == pytest.approx((pos[0], pos[1] + 15, pos[2]))
        lane, index = name.rsplit('_', 1)
        segments = spec['lanes'][lane]
        length, entry, end = segments[int(index)]
        angle = -2 * math.asin(rot[2])
        for direction, height in ((-1, entry), (1, end)):
            assert pos[2] + size[2]/2 * math.cos(angle) + direction * size[0]/2 * math.sin(angle) == pytest.approx(height)
        assert size[0] * math.cos(angle) == pytest.approx(length)
        assert 0 < spec['start_x'] < spec['goal_x'] < sum(segment[0] for segment in segments)
