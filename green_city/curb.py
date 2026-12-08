"""Run the city curb approach with a trained Green actor and measure sole clearance."""
import hashlib
from io import BytesIO
from itertools import product
from math import atan2

import numpy as np

from green_locomotion.forward_evidence import fallen_from_pose

from .episode import EPISODE, feet_on_top
from .street_slice import world_center

FOOT_NAMES = ('left_ankle_roll_link', 'right_ankle_roll_link')
BOX_SIGNS = np.array(list(product((-1., 1.), repeat=3)))
BOX_EDGES = tuple((i, i ^ bit) for i in range(8) for bit in (1, 2, 4) if not i & bit)
SOLE = BOX_SIGNS[:, 2] < 0.
APPROACH_M, APPROACH_SPEED_M_S, STOP_PAST_CURB_M = 4., .5, .5


def curb_start(layout):
    """Keep the authored city geometry and place the initial Green 4 m from the edge."""
    curb = layout['boxes'][layout['route']['curb']]
    return {**layout, 'start_xy': [curb[0] - APPROACH_M, layout['start_xy'][1]]}


def foot_box_vertices(source):
    """Read the two audited URDF sole collision boxes in their link frames."""
    boxes = []
    for name in FOOT_NAMES:
        collisions = source.findall(f"./link[@name='{name}']/collision")
        soles = [collision for collision in collisions if collision.find('geometry/box') is not None]
        if len(soles) != 1:
            raise ValueError(f'Expected one sole box on {name}')
        origin = soles[0].find('origin')
        box = soles[0].find('geometry/box')
        if any(map(float, origin.get('rpy', '0 0 0').split())):
            raise ValueError(f'Expected an axis-aligned sole collision box on {name}')
        center = np.array(origin.get('xyz', '0 0 0').split(), dtype=float)
        half_size = np.array(box.attrib['size'].split(), dtype=float) / 2
        boxes.append(center + BOX_SIGNS * half_size)
    return np.stack(boxes)


def clearance_at_edge(corners, edge_x, edge_z):
    """Minimum signed height of the box section at the curb's leading plane."""
    x = corners[:, 0] - edge_x
    if x.min() > 0. or x.max() < 0.:
        return None
    z = corners[:, 2]
    heights = [float(z[i]) for i in np.flatnonzero(x == 0.)]
    heights.extend(float(z[i] + (z[j] - z[i]) * -x[i] / (x[j] - x[i]))
                   for i, j in BOX_EDGES if x[i] * x[j] < 0.)
    return min(heights) - edge_z


class CurbApproach:
    def __init__(self, layout, foot_vertices):
        curb = layout['boxes'][layout['route']['curb']]
        self.edge_x, _, self.edge_z = world_center(layout, (curb[0], 0., curb[5]))
        self.height = layout['route']['curb_height_m']
        self.stop_x = self.edge_x + (curb[3] - curb[0]) + STOP_PAST_CURB_M
        self.foot_vertices = foot_vertices
        self.stopped_at = None
        self.hold_started = None
        self.fall_time_s = None
        self.samples = []
        self.closest_x = [float('-inf'), float('-inf')]
        self.closest_z = [None, None]
        self.min_clearance = [None, None]

    def command(self, pose, time_s, walking):
        """Track the centerline through velocity commands and stop beyond the curb."""
        x, y, _, qx, qy, qz, qw = map(float, pose)
        if self.stopped_at is None and x >= self.stop_x:
            self.stopped_at = time_s
        if self.stopped_at is not None or not walking:
            return dict(lin_vel_x=0., ang_vel_z=0.)
        yaw = atan2(2. * (qw * qz + qx * qy), 1. - 2. * (qy * qy + qz * qz))
        target_yaw = atan2(-y, 1.5)
        return dict(lin_vel_x=APPROACH_SPEED_M_S, ang_vel_z=float(np.clip(1.5 * (target_yaw - yaw), -.4, .4)))

    def hold_complete(self, row, layout):
        """Request a stop on first double support and allow a full second of sustained contact."""
        if not all(feet_on_top(row, layout)):
            self.hold_started = None
            return False
        time_s = row['sim_time_s']
        if self.stopped_at is None:
            self.stopped_at = time_s
        if self.hold_started is None:
            self.hold_started = time_s
        return time_s - self.hold_started >= EPISODE['hold_s']

    def sample(self, time_s, foot_pose, base_z, gravity_z):
        """Use the real link orientations to transform the collision boxes into world space."""
        if self.fall_time_s is not None:
            return False
        if fallen_from_pose(base_z, gravity_z):
            self.fall_time_s = time_s
            return True
        foot_pose = np.asarray(foot_pose)
        if not np.isfinite(foot_pose).all():
            raise ValueError('Nonfinite sole pose')
        qvec, qw = foot_pose[:, None, 3:6], foot_pose[:, None, 6:7]
        cross = 2. * np.cross(qvec, self.foot_vertices)
        corners = self.foot_vertices + qw * cross + np.cross(qvec, cross) + foot_pose[:, None, :3]
        for index, foot in enumerate(corners):
            sole = foot[SOLE]
            front_x = float(sole[:, 0].max())
            if front_x > self.closest_x[index]:
                self.closest_x[index] = front_x
                self.closest_z[index] = float(sole[sole[:, 0] >= front_x - 1e-6, 2].min() - self.edge_z)
            gap = clearance_at_edge(foot, self.edge_x, self.edge_z)
            if gap is not None:
                previous = self.min_clearance[index]
                self.min_clearance[index] = gap if previous is None else min(gap, previous)
                self.samples.append([time_s, FOOT_NAMES[index], gap])
        return False

    def metrics(self):
        return {
            'edge_x_m': self.edge_x,
            'curb_height_m': self.height,
            'fall_time_s': self.fall_time_s,
            'sole_min_clearance_m': dict(zip(FOOT_NAMES, self.min_clearance)),
            'sole_distance_to_edge_m': {name: max(0., self.edge_x - x) for name, x in zip(FOOT_NAMES, self.closest_x)},
            'sole_height_at_closest_m': {name: self.closest_z[index] for index, name in enumerate(FOOT_NAMES)
                                         if self.closest_x[index] < self.edge_x},
            'clearance_samples': len(self.samples),
        }


def curb_ground(layout, missing=float('nan')):
    """Sample the top of the authored road, sidewalk, and curb collision boxes."""
    import torch

    names = ('road', 'sidewalk', layout['route']['curb'], layout['route']['top'])
    surfaces = (layout['boxes'][name] for name in names)
    bounds = [(world_center(layout, box[:3]), world_center(layout, box[3:])) for box in surfaces]

    def height_at(x, y):
        ground = torch.full_like(x, missing)
        for (left, near, _), (right, far, height) in bounds:
            within = (left <= x) & (x <= right) & (near <= y) & (y <= far)
            ground = torch.where(within, height, ground)
        return ground

    return height_at


def attach_curb_actor(policy, env, checkpoint, layout):
    """Use the exported 116 + 153 observation actor through the native Green joint interface."""
    import torch
    from isaaclab.sensors import patterns
    from isaaclab.utils.math import quat_apply_yaw

    weights = checkpoint.read_bytes()
    model = torch.jit.load(BytesIO(weights), map_location=env.device).eval()
    checkpoint_sha = hashlib.sha256(weights).hexdigest()
    cfg = patterns.GridPatternCfg(size=(1.6, .8), resolution=.1)
    grid, _ = cfg.func(cfg, env.device)
    if grid.shape != (153, 3):
        raise ValueError('Unexpected city scan grid')
    robot = env.scene['robot']
    pelvis = robot.body_names.index('pelvis_link')
    height_at = curb_ground(layout)

    def infer(observations):
        obs = torch.as_tensor(observations, device=env.device)
        pose = robot.data.body_link_pose_w.torch[0, pelvis]
        points = pose[:3] + quat_apply_yaw(pose[3:].expand(len(grid), -1).contiguous(), grid)
        ground = height_at(*points[:, :2].T)
        scan = (pose[2] - ground - .9).nan_to_num(0.).clamp(-.5, .5).unsqueeze(0)
        return model(torch.cat((obs, scan), dim=-1)).clamp(-10., 10.).cpu().numpy()

    policy.controller.inference = infer
    return checkpoint_sha


def guard_root_writes(robot):
    """Fail the evaluation if anything tries to write a root state after initialization."""
    def forbidden(*args, **kwargs):
        raise RuntimeError('Root write attempted during curb evaluation')

    for name in dir(robot):
        if name.startswith('write_root_') and '_to_sim' in name:
            setattr(robot, name, forbidden)
