"""Behavioral recovery-objective and native actor-transfer contracts."""
import unittest
try:
    import torch
except ImportError:
    torch = None


@unittest.skipUnless(torch is not None, 'requires pinned runtime torch')
class BalanceObjectiveTests(unittest.TestCase):
    def test_each_recovery_error_reduces_score_before_fall(self):
        from green_wheels.learning import balance_objective
        # Equal healthy support/height; independently disturb each measured recovery variable.
        gy = torch.tensor([0., .15, 0., 0., 0.])
        vy = torch.tensor([0., 0., .25, 0., 0.])
        wx = torch.tensor([0., 0., 0., .75, 0.])
        q = torch.zeros(5, 8); q[4] = .3
        score, terms = balance_objective(gy, vy, wx, q, torch.ones(5, dtype=torch.bool))
        self.assertAlmostEqual(score[0].item(), 1.)
        for i in range(1, 5):
            self.assertLess(score[i].item(), score[0].item())
            self.assertGreater(score[i].item(), 0.)
        self.assertEqual(set(terms), {'roll_tilt', 'lateral_velocity', 'roll_rate', 'posture'})

    def test_fallen_airborne_and_evasive_postures_cannot_gain_balance_reward(self):
        from green_wheels.learning import balance_objective, reward_terms
        # Fast zero-tilt lateral escape, rotating in place, and crouch/drift must lose bonus.
        gy = torch.tensor([0., 0., 0., 0., 0., 0.])
        vy = torch.tensor([0., 0., 0., 1., 0., 0.])
        wx = torch.tensor([0., 0., 0., 0., 3., 0.])
        q = torch.zeros(6, 8); q[5] = .6
        supported = torch.tensor([True, False, False, True, True, True])
        score, _ = balance_objective(gy, vy, wx, q, supported)
        self.assertEqual(score[1].item(), 0.)
        self.assertEqual(score[2].item(), 0.)
        self.assertTrue(bool((score[3:] < score[0]).all()))
        old = reward_terms(torch.zeros(6), torch.zeros(6), torch.zeros(6, 2),
                           torch.tensor([-1., 0., -1., -1., -1., -1.]),
                           torch.tensor([1.28, .9, 1.28, 1.28, 1.28, 1.28]), supported)
        integrated = old['upright']*score*2.*.01
        self.assertTrue(bool((integrated >= 0.).all() & (integrated <= .02).all()))
        self.assertEqual(integrated[1].item(), 0.)
        self.assertEqual(integrated[2].item(), 0.)
        self.assertLess(old['survive'][1].item(), 0.)
        # Batch entries are isolated; mirror lateral signs leave costs unchanged.
        mirror, _ = balance_objective(-gy, -vy, -wx, -q, supported)
        self.assertTrue(torch.equal(score, mirror))
        q[0] = .6
        changed, _ = balance_objective(gy, vy, wx, q, supported)
        self.assertTrue(torch.equal(score[1:], changed[1:]))


@unittest.skipUnless(torch is not None, 'requires pinned RSL runtime')
class ActorTransferTests(unittest.TestCase):
    def test_checkpoint_mapped_to_cuda_restores_cpu_and_device_rng_exactly(self):
        import tempfile
        import random
        import numpy as np
        from green_wheels.resume import rng_state, restore_rng
        if not torch.cuda.is_available():
            self.skipTest('requires actual CUDA checkpoint map_location')
        original = rng_state()
        try:
            state = rng_state()
            with tempfile.TemporaryFile() as file:
                torch.save(state, file)
                file.seek(0)
                mapped = torch.load(file, map_location='cuda:0', weights_only=False)
            expected = (random.random(), np.random.random(), torch.rand(4), torch.rand(4, device='cuda:0'))
            restore_rng(mapped)
            actual = (random.random(), np.random.random(), torch.rand(4), torch.rand(4, device='cuda:0'))
            self.assertEqual(actual[:2], expected[:2])
            self.assertTrue(torch.equal(actual[2], expected[2]))
            self.assertTrue(torch.equal(actual[3], expected[3]))
        finally:
            restore_rng(original)

    def test_native_transfer_preserves_actor_but_resets_value_and_adam(self):
        from green_wheels.resume import transfer_actor
        from rsl_rl.algorithms import PPO
        from rsl_rl.models import MLPModel
        from tensordict import TensorDict
        from green_wheels.resume import tensor_error
        obs = TensorDict({'policy': torch.zeros(2, 6)}, batch_size=[2])
        def make():
            actor = MLPModel(obs, {'actor': ['policy']}, 'actor', 2, hidden_dims=[4],
                obs_normalization=True, distribution_cfg={
                    'class_name': 'rsl_rl.modules.distribution:GaussianDistribution', 'init_std': .3})
            critic = MLPModel(obs, {'critic': ['policy']}, 'critic', 1, hidden_dims=[4], obs_normalization=True)
            return PPO(actor, critic, None, device='cpu', entropy_coef=0.)
        torch.manual_seed(17)
        parent = make()
        parent.actor(obs).sum().backward()
        parent.critic(obs).sum().backward()
        parent.optimizer.step()
        parent.optimizer.param_groups[0]['lr'] = 1e-5
        checkpoint = parent.save()
        checkpoint['iter'] = 7
        config = dict(entropy_coef=0., gamma=.99)
        checkpoint['infos'] = dict(training_contract=dict(version=2, stage='stand', control_dt=.01),
                                   algorithm_config=config)
        child = make()
        fresh_critic = {k: v.clone() for k, v in child.critic.named_parameters()}
        protocol = transfer_actor(child, checkpoint, dict(version=3, stage='stand', control_dt=.01), config)
        self.assertEqual(tensor_error(parent.actor.state_dict(), child.actor.state_dict()), 0.)
        self.assertEqual(tensor_error(fresh_critic, dict(child.critic.named_parameters())), 0.)
        self.assertNotEqual(tensor_error(dict(parent.critic.named_parameters()), fresh_critic), 0.)
        self.assertEqual(child.optimizer.state_dict()['state'], {})
        self.assertEqual(child.learning_rate, 1e-5)
        self.assertEqual(protocol['changed_contract']['before']['version'], 2)
        with self.assertRaises(ValueError):
            transfer_actor(child, checkpoint, dict(version=3, stage='turn', control_dt=.01), config)
        with self.assertRaises(ValueError):
            transfer_actor(child, checkpoint, dict(version=3, stage='stand', control_dt=.01), dict(config, gamma=.8))
