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


def test_ball_scoring_in_quay_coordinates():
    from green_city.quay_scoring import basket_crossed, goal_crossed
    import json
    from green_city.street_slice import LAYOUT_PATH
    spec = json.loads(LAYOUT_PATH.with_name('green_city_courtyard.json').read_text())
    goal, basket = spec['soccer'], spec['basket']
    assert goal_crossed((4, 2, .12), (6, 2, .12), goal)
    assert not goal_crossed((4, 1, .12), (6, 1, .12), goal)
    assert not goal_crossed((6, 2, .12), (4, 2, .12), goal)
    assert basket_crossed((5, 6, 1.6), (5, 6, 1.1), basket)
    assert not basket_crossed((5.2, 6, 1.6), (5.2, 6, 1.1), basket)
    assert not basket_crossed((5, 6, 1.1), (5, 6, 1.6), basket)
