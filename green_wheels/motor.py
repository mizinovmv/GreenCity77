"""SI simulation assumptions, not identified Green hardware ratings."""
from dataclasses import dataclass
import math


@dataclass(frozen=True)
class Motor:
    stall_nm: float = 30.
    no_load_rad_s: float = 20.

    def __post_init__(self):
        if not all(math.isfinite(v) and v > 0 for v in (self.stall_nm, self.no_load_rad_s)):
            raise ValueError('Motor limits must be finite and positive')

    def limit(self, command_nm, speed_rad_s):
        if not all(math.isfinite(v) for v in (command_nm, speed_rad_s)):
            raise ValueError('Nonfinite motor input')
        low = -self.stall_nm * max(0., min(1., 1. + speed_rad_s / self.no_load_rad_s))
        high = self.stall_nm * max(0., min(1., 1. - speed_rad_s / self.no_load_rad_s))
        return max(low, min(command_nm, high))


def periodic(angle_rad):
    """Future policy observation; continuous position itself is never wrapped/reset."""
    return math.sin(angle_rad), math.cos(angle_rad)


def load_profile(path):
    import json
    from pathlib import Path
    p = json.loads(Path(path).read_text())
    for name in ('radius_m', 'width_m', 'wheel_mass_kg', 'adapter_mass_kg', 'friction', 'root_height_m'):
        if not math.isfinite(p[name]) or p[name] <= 0:
            raise ValueError(f'Invalid {name}')
    for name in ('axle_offset_m', 'adapter_size_m'):
        if len(p[name]) != 3 or not all(math.isfinite(v) for v in p[name]):
            raise ValueError(f'Invalid {name}')
    if any(v <= 0 for v in p['adapter_size_m']):
        raise ValueError('Nonpositive adapter size')
    # Audited stock foot box/mesh minimum z=-.0451 in ankle_roll frame.
    if p['axle_offset_m'][2] + p['radius_m'] > -.0451 - .01:
        raise ValueError('Wheel intersects preserved stock sole clearance envelope')
    Motor(p['stall_nm'], p['no_load_rad_s'])
    return p


def audit_ankles(root):
    result = {}
    for side in ('left', 'right'):
        for kind, axis, limits in (('pitch', [0., 1., 0.], (-1.221, .872)),
                                   ('roll', [1., 0., 0.], (-.436, .436))):
            name = side + '_ankle_' + kind + '_joint'
            joint = root.find(f"joint[@name='{name}']")
            if joint is None or joint.get('type') != 'revolute':
                raise ValueError(f'Expected stock limited ankle: {name}')
            actual_axis = [float(v) for v in joint.find('axis').get('xyz').split()]
            actual = tuple(float(joint.find('limit').get(k)) for k in ('lower', 'upper'))
            if actual_axis != axis or any(abs(a-b) > 1e-6 for a,b in zip(actual, limits)):
                raise ValueError(f'Stock ankle axis/limit mismatch: {name}')
            result[name] = {'axis': actual_axis, 'limits_rad': actual}
    return result
