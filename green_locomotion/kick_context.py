"""Expose the observed football position in the route frame."""

from math import cos, sin

import numpy as np


def collect_kick_context(poses, assignments, balls):
    context = np.zeros((len(assignments), 3), dtype=np.float32)
    for i, assignment in enumerate(assignments):
        route = assignment.route
        ball = balls.get(route.name)
        if route.duty != "football" or ball is None:
            continue
        dx, dy = np.asarray(ball.xyz[:2]) - poses[i, :2]
        c, s = cos(route.heading), sin(route.heading)
        context[i] = dx * c + dy * s, dy * c - dx * s, 1.
    return context
