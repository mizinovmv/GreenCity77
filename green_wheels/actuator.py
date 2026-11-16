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


class WheelVelocityMotor(WheelMotor):
    """1ms feedback in Articulation.write_data_to_sim -> explicit torque compute."""
    def compute(self, control_action, joint_pos, joint_vel):
        from .velocity import velocity_effort
        # Forbid a hidden feed-forward effort path around the speed controller.
        if not bool(torch.isfinite(control_action.joint_efforts).all()) or bool(
                (control_action.joint_efforts != 0.).any()):
            raise ValueError('Velocity interface forbids feed-forward wheel effort')
        self.computed_effort = velocity_effort(control_action.joint_velocities, joint_vel)
        self.applied_effort = self._clip_effort(self.computed_effort, joint_vel)
        control_action.joint_efforts = self.applied_effort
        control_action.joint_positions = None
        control_action.joint_velocities = None
        return control_action


@configclass
class WheelVelocityMotorCfg(WheelMotorCfg):
    class_type = WheelVelocityMotor
