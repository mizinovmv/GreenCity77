"""Privileged support features distinguish aliased physical states, without actor leak."""
import unittest
try:
    import torch
except ImportError:
    torch = None


@unittest.skipUnless(torch is not None, 'requires pinned runtime torch')
class SupportCriticTests(unittest.TestCase):
    def test_support_features_distinguish_aliases_and_ignore_lateral_or_negative_force(self):
        from green_wheels.support_critic import support_features
        # Same actor input q,dq,g,v; higher root/airborne support is missing from it.
        h = torch.tensor([1.28, 1.78, 1.28])
        force = torch.tensor([[[900., 0., 100.], [0., 0., 100.]],
                              [[900., 0., 0.], [0., 0., -100.]],
                              [[0., 0., 100.], [0., 0., 100.]]])
        actual = support_features(h, force, torch.full((3,), 200.))
        self.assertEqual(actual.shape, (3, 3))
        self.assertTrue(torch.equal(actual[0], actual[2]))
        self.assertTrue(torch.equal(actual[1, 1:], torch.zeros(2)))
        self.assertAlmostEqual(actual[0, 1].item(), 1/3, places=6)
        self.assertGreater(actual[1, 0], actual[0, 0])
        from green_wheels.learning import reward_terms
        values = reward_terms(torch.zeros(3),torch.zeros(3),torch.zeros(3,2),
            torch.full((3,),-1.),h,torch.tensor([True,False,True]))
        self.assertGreater(values['upright'][0],values['upright'][1])
        # Lower root aliases the same actor state too, but changes the actual fall predicate.
        lower = support_features(torch.tensor([.9]),force[:1],torch.tensor([200.]))
        self.assertLess(lower[0,0],actual[0,0])
        for bad in (float('nan'), float('inf')):
            broken = force.clone(); broken[0, 0, 0] = bad
            with self.assertRaises(ValueError): support_features(h, broken, torch.full((3,), 200.))
        with self.assertRaises(ValueError): support_features(h, force, torch.zeros(3))

    def make_algorithm(self, privileged):
        from rsl_rl.models import MLPModel
        from rsl_rl.algorithms import PPO
        from tensordict import TensorDict
        obs = TensorDict({'policy':torch.randn(8,166)},batch_size=[8])
        if privileged:
            obs['critic'] = torch.cat((obs['policy'],torch.rand(8,3)),-1)
        actor = MLPModel(obs,{'actor':['policy']},'actor',43,hidden_dims=[128,128],activation='elu',
            obs_normalization=True, distribution_cfg={'class_name':'rsl_rl.modules.distribution:GaussianDistribution','init_std':.3})
        critic = MLPModel(obs,{'critic':['critic' if privileged else 'policy']},'critic',1,
            hidden_dims=[128,128],activation='elu',obs_normalization=True)
        return PPO(actor,critic,None,device='cpu'),obs

    def parent(self):
        from green_wheels.velocity import training_contract
        alg,obs = self.make_algorithm(False)
        alg.actor.update_normalization(obs);alg.critic.update_normalization(obs)
        (alg.actor(obs).sum()+alg.critic(obs).sum()+sum(p.sum() for p in alg.actor.parameters())).backward()
        alg.optimizer.step();alg.optimizer.zero_grad()
        state = alg.save()
        import copy
        return alg,obs,copy.deepcopy(dict(state,iter=704,infos=dict(
            training_contract=training_contract(2,'stand',.01,'velocity-v1'),algorithm_config={'entropy_coef':0.})))

    def test_native_migration_preserves_functions_statistics_moments_and_rng_then_strict_resume(self):
        import copy
        from green_wheels.support_critic import migrate,contract
        from green_wheels.resume import tensor_error,rng_state
        old,obs,parent = self.parent()
        alg,extra = self.make_algorithm(True)
        extra['policy'] = obs['policy'];extra['critic'][:,:166] = obs['policy']
        rng = rng_state()
        result = migrate(alg,parent,contract(),{'entropy_coef':0.},extra)
        self.assertTrue(torch.equal(rng['torch'],torch.get_rng_state()))
        self.assertEqual(tensor_error(parent['actor_state_dict'],alg.actor.state_dict()),0.)
        old.eval_mode()
        self.assertEqual(tensor_error(old.actor(obs),alg.actor(extra)),0.)
        self.assertLessEqual(tensor_error(old.critic(obs),alg.critic(extra)),1e-5)
        self.assertEqual(result['actor_privileged_leak_error'],0.)
        for key in ('_mean','_var','_std'):
            self.assertTrue(torch.equal(getattr(old.critic.obs_normalizer,key),getattr(alg.critic.obs_normalizer,key)[:,:166]))
        a = alg.save()['optimizer_state_dict'];b = parent['optimizer_state_dict']
        for row in result['optimizer_parameter_order']:
            for key in ('step','exp_avg','exp_avg_sq'):
                actual = a['state'][row['index']][key];expected = b['state'][row['index']][key]
                if actual.shape != expected.shape:
                    self.assertTrue(torch.equal(actual[:,:166],expected));self.assertEqual(actual[:,166:].abs().max(),0.)
                else:self.assertTrue(torch.equal(actual,expected))
        snapshot = copy.deepcopy(alg.save())
        alg.load(snapshot,None,True)
        self.assertEqual(tensor_error(snapshot,alg.save()),0.)
        # Real native backward+Adam must accept migrated columns, not merely deserialize them.
        alg.train_mode();alg.optimizer.zero_grad()
        (alg.actor(extra).sum()+alg.critic(extra).sum()).backward();alg.optimizer.step()
        self.assertTrue(torch.isfinite(alg.critic(extra)).all())
        self.assertGreater(alg.critic.mlp[0].weight[:,166:].abs().max(),0.)

    def test_invalid_contract_leak_and_nan_rejected_before_live_state_changes(self):
        import copy
        from green_wheels.support_critic import migrate,contract
        from green_wheels.resume import tensor_error,validate_contract
        _,_,parent = self.parent()
        for mutation in ('torque','leak','nan','adam-shape'):
            alg,obs = self.make_algorithm(True);before = copy.deepcopy(alg.save());bad = copy.deepcopy(parent)
            if mutation == 'torque':bad['infos']['training_contract'].pop('wheel_control')
            if mutation == 'leak':alg.actor.obs_groups=['critic']
            if mutation == 'nan':bad['critic_state_dict']['mlp.0.weight'][0,0]=float('nan')
            if mutation == 'adam-shape':bad['optimizer_state_dict']['state'][0]['exp_avg']=torch.zeros(1)
            with self.assertRaises((ValueError,AssertionError)):migrate(alg,bad,contract(),{'entropy_coef':0.},obs)
            self.assertEqual(tensor_error(before,alg.save()),0.)
        with self.assertRaises(ValueError):validate_contract(parent['infos'],contract())
        with self.assertRaises(ValueError):validate_contract({'training_contract':contract()},parent['infos']['training_contract'])


class SupportOptionsTests(unittest.TestCase):
    def test_opt_in_requires_declared_velocity_checkpoint_and_keeps_legacy_path(self):
        from types import SimpleNamespace
        from green_wheels.support_critic import validate_options
        values = dict(support_critic=True,migrate_support_critic=True,checkpoint='parent.pt',
            actor_transfer=False,wheel_control='velocity-v1',safe_terminal=True,balance_objective='legacy',
            entropy_coef=0.,stage='stand',mode='train',matched_evaluation=True)
        validate_options(SimpleNamespace(**values))
        for change in ({'support_critic':False},{'checkpoint':None},{'actor_transfer':True},
                       {'wheel_control':'torque'},{'safe_terminal':False},{'balance_objective':'lateral-v1'},
                       {'entropy_coef':.005},{'stage':'turn'},{'mode':'debug'},{'matched_evaluation':False}):
            with self.assertRaises(ValueError):validate_options(SimpleNamespace(**dict(values,**change)))
        validate_options(SimpleNamespace(support_critic=False,migrate_support_critic=False))
