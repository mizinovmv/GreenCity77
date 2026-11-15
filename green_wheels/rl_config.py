"""Installed RSL-RL 5.5 PPO; no replacement optimizer or algorithm."""
from isaaclab.utils import configclass
from isaaclab_rl.rsl_rl import RslRlMLPModelCfg, RslRlOnPolicyRunnerCfg, RslRlPpoAlgorithmCfg


@configclass
class WheelPPOCfg(RslRlOnPolicyRunnerCfg):
    num_steps_per_env = 32
    max_iterations = 64
    save_interval = 16
    experiment_name = 'green_wheel_whole_body_pilot'
    clip_actions = 1.
    obs_groups = {'actor': ['policy'], 'critic': ['policy']}
    actor = RslRlMLPModelCfg(hidden_dims=[128, 128], activation='elu', obs_normalization=True,
        distribution_cfg=RslRlMLPModelCfg.GaussianDistributionCfg(init_std=.3))
    critic = RslRlMLPModelCfg(hidden_dims=[128, 128], activation='elu', obs_normalization=True)
    algorithm = RslRlPpoAlgorithmCfg(value_loss_coef=1., use_clipped_value_loss=True, clip_param=.2,
        entropy_coef=.005, num_learning_epochs=5, num_mini_batches=4, learning_rate=.0003,
        schedule='adaptive', gamma=.99, lam=.95, desired_kl=.01, max_grad_norm=1.)
