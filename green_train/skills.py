"""Skill catalog and failure-weighted sampling for one shared Green policy."""
from dataclasses import dataclass

import numpy as np

COMMANDS = ('lin_vel_x', 'lin_vel_y', 'ang_vel_z', 'root_height', 'roll', 'pitch', 'arm_blend')
DEFAULT_HEIGHT_M = .9


@dataclass(frozen=True)
class Skill:
    name: str
    weight: float
    ranges: tuple
    terrain: str = 'flat'
    push: bool = False
    payload_kg: tuple = (0., 0.)


def _ranges(**values):
    base = {name: (0., 0.) for name in COMMANDS}
    base['root_height'] = (DEFAULT_HEIGHT_M, DEFAULT_HEIGHT_M)
    return tuple(sorted({**base, **values}.items()))


SKILLS = (
    Skill('stand', .08, _ranges()),
    Skill('walk', .14, _ranges(lin_vel_x=(.25, 1.2))),
    Skill('arc', .08, _ranges(lin_vel_x=(.3, .7), ang_vel_z=(-.7, .7))),
    Skill('turn', .07, _ranges(ang_vel_z=(-1., 1.))),
    Skill('side_back', .08, _ranges(lin_vel_x=(-.4, 0.), lin_vel_y=(-.3, .3))),
    Skill('squat', .08, _ranges(root_height=(.65, .9))),
    Skill('lean', .07, _ranges(roll=(-.1, .1), pitch=(-.3, .3))),
    Skill('arms_stand', .08, _ranges(arm_blend=(-1., 1.))),
    Skill('arms_walk', .06, _ranges(lin_vel_x=(.25, .7), arm_blend=(-1., 1.))),
    Skill('push', .07, _ranges(lin_vel_x=(0., .7)), push=True),
    Skill('payload', .05, _ranges(lin_vel_x=(0., .5), arm_blend=(-.5, .5)), payload_kg=(0., 10.)),
    Skill('steps', .14, _ranges(lin_vel_x=(.3, .8)), terrain='steps'),
)
SKILL_NAMES = tuple(skill.name for skill in SKILLS)


def sample_commands(skill, rng, count):
    """Sample independent commands for robots assigned to one skill."""
    return {name: rng.uniform(low, high, count).astype(np.float32) if high > low else np.full(count, low, np.float32)
            for name, (low, high) in skill.ranges}


class AdaptiveSkillSampler:
    """Give hard skills more robots while every skill keeps a guaranteed share."""

    def __init__(self, skills=SKILLS, uniform_share=.6, smoothing=.05):
        if not 0. < uniform_share <= 1. or not 0. < smoothing <= 1.:
            raise ValueError('Invalid sampler settings')
        self.skills, self.uniform_share, self.smoothing = tuple(skills), uniform_share, smoothing
        weights = np.array([skill.weight for skill in self.skills], float)
        self.base = weights / weights.sum()
        self.failure = np.zeros(len(self.skills))

    def update(self, skill_ids, failed):
        """Update each observed skill from finished episodes only."""
        skill_ids, failed = np.asarray(skill_ids, int), np.asarray(failed, float)
        if skill_ids.shape != failed.shape:
            raise ValueError('skill_ids and failed must have one shape')
        for index in np.unique(skill_ids):
            rate = failed[skill_ids == index].mean()
            self.failure[index] += self.smoothing * (rate - self.failure[index])

    def probabilities(self):
        hard = self.base * self.failure
        if hard.sum() <= 0.:
            return self.base.copy()
        return self.uniform_share * self.base + (1. - self.uniform_share) * hard / hard.sum()

    def sample(self, rng, count):
        return rng.choice(len(self.skills), count, p=self.probabilities())
