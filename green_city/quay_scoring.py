"""One instance per environment. Positions use the courtyard's local metre frame."""
from math import dist


def crossing(previous, current, axis, plane, direction):
    a = direction * (previous[axis] - plane)
    b = direction * (current[axis] - plane)
    if a < 0 <= b:
        t = -a / (b - a)
        return tuple(p + t * (q - p) for p, q in zip(previous, current, strict=True))
    return None


def goal_crossed(previous, current, goal):
    radius = goal['ball_radius']
    point = crossing(previous, current, 0, goal['goal_x'] + radius, 1)
    return bool(point and abs(point[1] - goal['center_y']) + radius <= goal['width']/2
                and radius <= point[2] <= goal['height'] - radius)


def basket_crossed(previous, current, hoop):
    x, y, z = hoop['center']
    point = crossing(previous, current, 2, z, -1)
    return bool(point and dist(point[:2], (x, y)) + hoop['ball_radius']
                < hoop['radius'] - hoop['rim_thickness']/2)
