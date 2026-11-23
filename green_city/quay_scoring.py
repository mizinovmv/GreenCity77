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


def at_receiver(delivery, position, speed):
    x, y, z = position
    rx, ry = delivery['receiver_xy']
    width, length = delivery['receiver_size']
    resting_z = delivery['platform_height'] + .01 + delivery['parcel_size'][2]/2
    inside = (abs(x-rx) <= (width-delivery['parcel_size'][0])/2
              and abs(y-ry) <= (length-delivery['parcel_size'][1])/2)
    return inside and abs(z-resting_z) < .015 and speed < .03


class QuayEpisode:
    def __init__(self, spec):
        self.spec = spec
        self.previous = {}
        self.goals = self.baskets = 0
        self.hold = [0., 0.]
        self.held = [False, False]
        self.delivery = 'pickup'
        self.route = None
        self.settled = 0.

    def update(self, positions, forces, parcel_speed, dt):
        for name, rule, config, counter in (
            ('football', goal_crossed, 'soccer', 'goals'),
            ('basketball', basket_crossed, 'basket', 'baskets'),
        ):
            pos = positions[name]
            if name in self.previous and rule(self.previous[name], pos, self.spec[config]):
                setattr(self, counter, getattr(self, counter) + 1)
            self.previous[name] = pos

        for index, force in enumerate(forces[:2]):
            self.hold[index] = self.hold[index] + dt if force > 1. else 0.
            self.held[index] |= self.hold[index] >= self.spec['bars']['hold_s']

        delivery = self.spec['delivery']
        x, y, z = positions['parcel']
        touching = forces[2] > 1.
        if self.delivery == 'pickup':
            if touching and z > delivery['pickup'][2] + .05 and dist((x, y), delivery['pickup'][:2]) < .5:
                self.delivery = 'carry'
        elif self.delivery == 'carry':
            prev = self.previous.get('parcel')
            at_edge = prev and crossing(prev, (x, y, z), 0, 3., 1)
            if not touching:
                self.delivery = 'pickup'
            elif at_edge and 9 <= at_edge[1] <= 12:
                self.route = 'ramp' if abs(at_edge[1] - 11.3) <= .45 else 'curb'
                self.delivery = 'receive'
        elif self.delivery == 'receive':
            resting = at_receiver(delivery, (x, y, z), parcel_speed)
            self.settled = self.settled + dt if resting and not touching else 0.
            rx, ry = delivery['receiver_xy']
            width, length = delivery['receiver_size']
            if not touching and (abs(x-rx) > width/2 or abs(y-ry) > length/2):
                self.delivery = 'pickup'
                self.route = None
            if self.settled >= .5:
                self.delivery = 'delivered'
        self.previous['parcel'] = (x, y, z)

    def report(self):
        return dict(goals=self.goals, baskets=self.baskets, held=self.held.copy(),
                    contact_time_s=self.hold.copy(), delivery=self.delivery, route=self.route)
