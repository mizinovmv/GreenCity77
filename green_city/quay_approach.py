"""Keep the final walking approach inside its original physical corridor."""

from math import cos, sin

from .green_city_77_routes import CORRIDOR_M


def guide(route, xy, velocity, yaw, forward, lateral_cmd):
    left = (-sin(route.heading), cos(route.heading))
    _, lateral = route.coordinates(xy)
    across = velocity[0]*left[0]+velocity[1]*left[1]
    # The measured lead time and clearance leave ordinary approaches alone.
    predicted = lateral + .468 * across
    margin = .316
    full = CORRIDOR_M-.13
    warning = min(1., max(0., (abs(predicted)-margin)/(full-margin)))
    weight = warning*warning*(3.-2.*warning)
    speed = forward - max(0.,forward-.39)*weight
    correction = -.70*weight*predicted*cos(yaw-route.heading)
    return speed, max(-.31, min(.31, lateral_cmd+correction))
