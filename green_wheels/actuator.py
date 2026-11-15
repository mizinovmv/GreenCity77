"""Checked explicit torque dispatch, using the same SI envelope as Motor.limit."""
import torch
from isaaclab.actuators import IdealPDActuator, IdealPDActuatorCfg
from isaaclab.utils import configclass


class WheelMotor(IdealPDActuator):
    def _clip_effort(self, effort, joint_vel):
        if not bool(torch.isfinite(effort).all() & torch.isfinite(joint_vel).all()):
            raise ValueError('Nonfinite wheel command/state')
        cap, speed = self.cfg.actuator_effort_limit, self.cfg.actuator_velocity_limit
        lower = -cap * torch.clamp(1. + joint_vel / speed, 0., 1.)
        upper = cap * torch.clamp(1. - joint_vel / speed, 0., 1.)
        return torch.clamp(effort, lower, upper)


@configclass
class WheelMotorCfg(IdealPDActuatorCfg):
    class_type = WheelMotor
