"""Velocity targets are inputs to an explicit torque servo, never ideal drives."""
from isaaclab.envs.mdp.actions import JointVelocityAction, JointVelocityActionCfg
from isaaclab.utils import configclass
from .velocity import speed_reference


class WheelSpeedAction(JointVelocityAction):
    def process_actions(self, actions):
        reference = speed_reference(actions)
        self._raw_actions[:] = actions
        self._processed_actions[:] = reference

    def reset(self, env_ids=None):
        super().reset(env_ids)
        self._processed_actions[slice(None) if env_ids is None else env_ids] = 0.
        # Clear only selected target rows, even before the next apply_actions.
        self._asset.set_joint_velocity_target_index(target=self._processed_actions,
                                                    joint_ids=self._joint_ids)


@configclass
class WheelSpeedActionCfg(JointVelocityActionCfg):
    class_type = WheelSpeedAction
    scale = 20.
    use_default_offset = False
