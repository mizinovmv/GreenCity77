"""Original Green numerical drive profile on pinned Lab3 actuators.

PD gains come from the frozen WBC config. Rotor/friction/effort constants are
Green asset motor parameters, not the exploratory G1/standing drive profile.
"""
import torch
from isaaclab.actuators import IdealPDActuator, IdealPDActuatorCfg
from isaaclab.utils import configclass
from isaaclab.actuators.actuator_base import resolve_joint_parameter


class GreenFrictionPD(IdealPDActuator):
    def __init__(self, cfg, *args, **kwargs):
        super().__init__(cfg, *args, **kwargs)
        self.coulomb = resolve_joint_parameter(cfg.coulomb, 0., self.joint_names, self._num_envs, self._device)
        self.viscous = resolve_joint_parameter(cfg.viscous, 0., self.joint_names, self._num_envs, self._device)

    def compute(self, control_action, joint_pos, joint_vel):
        action = super().compute(control_action, joint_pos, joint_vel)
        # Original breakaway==Coulomb, so Stribeck amplitude is identically zero.
        friction = self.coulomb * torch.tanh(joint_vel / .02) + self.viscous * joint_vel
        self.computed_effort = action.joint_efforts - friction
        self.applied_effort = self._clip_effort(self.computed_effort, joint_vel)
        action.joint_efforts = self.applied_effort
        return action


@configclass
class GreenFrictionPDCfg(IdealPDActuatorCfg):
    class_type: type = GreenFrictionPD
    coulomb: dict[str, float] | float = 0.
    viscous: dict[str, float] | float = 0.


def parameters(name, config):
    # effort Nm, speed rad/s, armature kg m², Coulomb Nm, viscous Nm s/rad.
    groups = {
        'hip_pitch': (380., 130., .155952, 1.481, .338),
        'hip_roll': (330., 123., .32256, 2.492, .766),
        'hip_yaw': (150., 140., .061488, .576, .0069),
        'knee': (380., 130., .155952, 1.481, .338),
        'ankle': (90., 145., .043416, .876, .028),
        'torso': (150., 140., .061488, .576, .0069),
        'shoulder_pitch': (90., 145., .043416, .876, .028),
        'shoulder_roll': (90., 145., .043416, .876, .028),
        'shoulder_yaw': (36., 89., .024624, .23, .014),
        'elbow': (36., 89., .024624, .23, .014),
        'neck': (36., 89., .024624, .23, .014),
        'wrist': (16., 60., .005, .1227, .2726),
    }
    effort, speed, rotor, coulomb, viscous = next((v for k, v in groups.items() if k in name), (8.5, 25., .005, .005, .08))
    kp = config['control']['stiffness'].get(name, 40. if 'wrist' in name or 'thumb' in name else 10.)
    kd = config['control']['damping'].get(name, 2. if 'thumb' in name else 1.)
    if 'ankle' in name:
        ratio = .957 if '_u_' in name else .826
        scale = 2 * ratio**2
        kp, kd, rotor, viscous = [v * scale for v in (kp, kd, rotor, viscous)]
        effort *= 2 * ratio
        coulomb *= 2 * ratio
        speed /= ratio
    return dict(stiffness=kp, damping=kd, armature=rotor,
                actuator_effort_limit=effort, joint_effort_limit=effort,
                actuator_velocity_limit=speed, joint_velocity_limit=speed,
                coulomb=coulomb, viscous=viscous)
