"""Opt-in privileged support observations; never an actor/inference input."""
import copy

FEATURES = ['root_height_m/(1+abs(root_height_m))',
            'left_positive_world_Fz/(weight_N+left_positive_world_Fz)',
            'right_positive_world_Fz/(weight_N+right_positive_world_Fz)']
PARENT_SHA = '4c3e3fea8359a1de9f5d0ce2493c74ab75f8d7944e0b5b1a965fa82e2f36520b'


def contract():
    from .velocity import training_contract
    result = training_contract(2, 'stand', .01, 'velocity-v1')
    result.update(version=4, critic_support=dict(version=1, actor_dim=166, critic_dim=169,
        order=['policy166']+FEATURES, plane_world_z_m=0., gravity_m_s2=9.81,
        contact='native wheel net_forces_w; world Z positive only; latest 1ms substep; no history',
        migration='zero first-layer columns + expanded zero Adam moments; old steps/statistics preserved',
        parent_sha256=PARENT_SHA))
    return result


def validate_options(args):
    if args.support_critic or args.migrate_support_critic:
        if (not args.support_critic or not args.checkpoint or args.actor_transfer or
                args.wheel_control != 'velocity-v1' or not args.safe_terminal or
                args.balance_objective != 'legacy' or args.entropy_coef != 0. or args.stage != 'stand' or
                args.mode not in ('train', 'characterize') or not args.matched_evaluation):
            raise ValueError('Support critic requires explicit compatible safe legacy velocity checkpoint and matched protocol')


def support_features(height_m, force_w, weight_n):
    import torch
    if (force_w.shape != (height_m.shape[0], 2, 3) or weight_n.shape != height_m.shape or
            not bool(torch.isfinite(height_m).all() & torch.isfinite(force_w).all() &
                     torch.isfinite(weight_n).all() & (weight_n > 0).all())):
        raise ValueError('Invalid/nonfinite native height/contact/weight')
    fz = force_w[:, :, 2].clamp_min(0.)
    return torch.cat(((height_m/(1.+height_m.abs()))[:, None], fz/(weight_n[:, None]+fz)), -1)


def native_support(env):
    """No cached force/history: observation manager reads post-step or freshly reset sensor rows."""
    import torch
    robot = env.scene['robot']
    if not hasattr(env, 'green_support_maps'):
        import warp as wp
        from .learning import contact_mapping
        bodies, _ = robot.find_bodies(['left_wheel', 'right_wheel'], preserve_order=True)
        maps = []
        for side, body in zip(('left', 'right'), bodies):
            sensor = env.scene[side+'_contact']
            assert sensor.body_names == [side+'_wheel']
            poses = sensor.body_physx_view.get_transforms()
            poses = poses if isinstance(poses, torch.Tensor) else wp.to_torch(poses)
            maps.append(contact_mapping(robot.data.body_link_pos_w.torch[:, body], poses[:, :3]))
        env.green_support_maps = maps
    force = torch.stack([env.scene[side+'_contact'].data.net_forces_w.torch[mapping, 0]
                         for side, mapping in zip(('left', 'right'), env.green_support_maps)], 1)
    return support_features(robot.data.root_pos_w.torch[:, 2], force,
                            robot.data.body_mass.torch.sum(-1)*9.81)


def migrate(algorithm, checkpoint, expected, requested_algorithm, obs):
    """Single explicit v2->v4 migration on installed RSL5.5.1; strict everywhere else."""
    import torch
    from .resume import algorithm_change, tensor_error, rng_state, restore_rng
    from .velocity import training_contract
    from rsl_rl.models import MLPModel
    from tensordict import TensorDict
    previous = training_contract(2, 'stand', .01, 'velocity-v1')
    if checkpoint['infos']['training_contract'] != previous or expected != contract():
        raise ValueError('Only declared velocity-v2 to support-critic-v4 migration allowed')
    algorithm_change(checkpoint['infos']['algorithm_config'], requested_algorithm)
    if (algorithm.actor.obs_groups != ['policy'] or algorithm.actor.obs_dim != 166 or
            algorithm.critic.obs_groups != ['critic'] or algorithm.critic.obs_dim != 169 or
            obs['policy'].shape[-1] != 166 or obs['critic'].shape[-1] != 169 or
            not torch.equal(obs['critic'][:, :166], obs['policy']) or
            not bool(torch.isfinite(obs['critic']).all())):
        raise ValueError('Privileged feature leak or invalid observation routing')
    if algorithm.optimizer.state_dict()['state']:
        raise ValueError('Migration must precede any optimizer update')
    # Construct the exact old topology to prove native named parameter order/shapes.
    rng = rng_state()
    try:
        old = MLPModel(obs, {'critic':['policy']}, 'critic', 1, hidden_dims=[128,128],
                       activation='elu', obs_normalization=True).to(algorithm.device)
        old.load_state_dict(checkpoint['critic_state_dict'], strict=True)
        state = copy.deepcopy(checkpoint)
        first = next(name for name, module in old.named_modules() if isinstance(module, torch.nn.Linear))+'.weight'
        target = copy.deepcopy(algorithm.critic.state_dict())
        for key, value in state['critic_state_dict'].items():
            if key == first:
                target[key].zero_(); target[key][:, :166].copy_(value)
            elif key in ('obs_normalizer._mean', 'obs_normalizer._var', 'obs_normalizer._std'):
                target[key].fill_(0. if key.endswith('_mean') else 1.)
                target[key][:, :166].copy_(value)
            else:
                if target[key].shape != value.shape:
                    raise ValueError('Undeclared critic shape change: '+key)
                target[key].copy_(value)
        state['critic_state_dict'] = target
        # RSL PPO chains actor.parameters(), critic.parameters() in one Adam group.
        named = [('actor.'+n, p) for n,p in algorithm.actor.named_parameters()]+[
                 ('critic.'+n,p) for n,p in old.named_parameters()]
        new_named = [('actor.'+n,p) for n,p in algorithm.actor.named_parameters()]+[
                     ('critic.'+n,p) for n,p in algorithm.critic.named_parameters()]
        groups = state['optimizer_state_dict']['param_groups']
        if (len(groups) != 1 or len(groups[0]['params']) != len(named) or
                [n for n,_ in named] != [n for n,_ in new_named] or
                [id(p) for p in algorithm.optimizer.param_groups[0]['params']] != [id(p) for _,p in new_named]):
            raise ValueError('Unproven native Adam parameter order')
        order = []
        for index, (name, parameter), (_, new_parameter) in zip(groups[0]['params'], named, new_named):
            moments = state['optimizer_state_dict']['state'][index]
            if set(moments) != {'step','exp_avg','exp_avg_sq'} or moments['step'].numel() != 1:
                raise ValueError('Unknown Adam state contract')
            for key in ('exp_avg','exp_avg_sq'):
                if moments[key].shape != parameter.shape:
                    raise ValueError('Adam parameter shape/order mismatch: '+name)
                if name == 'critic.'+first:
                    expanded = torch.zeros_like(new_parameter)
                    expanded[:, :166].copy_(moments[key]); moments[key] = expanded
                elif parameter.shape != new_parameter.shape:
                    raise ValueError('Undeclared optimizer shape change')
            order.append(dict(index=index, name=name, old_shape=list(parameter.shape), new_shape=list(new_parameter.shape)))
        for key in ('actor_state_dict','critic_state_dict','optimizer_state_dict'):
            tensor_error(state[key],state[key])  # reject all nonfinite training state before load
        algorithm.load(state, None, True)
        algorithm.eval_mode(); old.eval()
        with torch.inference_mode():
            reference = old(obs)
            errors = []
            for extra in (obs['critic'][:,166:], torch.zeros_like(obs['critic'][:,166:]), torch.ones_like(obs['critic'][:,166:])):
                test = TensorDict({'policy':obs['policy'], 'critic':torch.cat((obs['policy'],extra),-1)}, batch_size=obs.batch_size)
                errors.append(tensor_error(reference, algorithm.critic(test)))
            # Extra group never participates in actor. Missing critic is valid deployment input.
            only_actor = TensorDict({'policy':obs['policy']}, batch_size=obs.batch_size)
            actor_error = tensor_error(algorithm.actor(obs), algorithm.actor(only_actor))
        assert max(errors) <= 1e-5, errors
        assert tensor_error(checkpoint['actor_state_dict'], algorithm.actor.state_dict()) == 0.
        assert actor_error == 0.
        return dict(semantics='function-preserving critic migration, NOT exact old-contract resume',
            critic_value_errors=errors, actor_privileged_leak_error=actor_error, actor_state_error=0.,
            optimizer='all old moments/steps/LR preserved; new critic columns and moments zero',
            optimizer_parameter_order=order, parent_iteration=checkpoint['iter'], changed_contract=dict(before=previous,after=expected))
    finally:
        restore_rng(rng)


def verify_native(wrapped, runner, audit, probe=False):
    """Resolve latest native force rows and prove no actor leak/neighbor reset corruption."""
    from tensordict import TensorDict
    import torch
    from .resume import tensor_error, rng_state, restore_rng
    from .rl_audit import save
    env = wrapped.unwrapped
    robot = env.scene['robot']
    rng = rng_state()
    try:
        assert bool((env.scene.env_origins[:,2] == 0.).all()), 'Flat floor assumption violated'
        from pxr import Usd, UsdGeom, UsdPhysics
        from isaacsim.core.utils.stage import get_current_stage
        planes = [prim for prim in Usd.PrimRange(get_current_stage().GetPrimAtPath('/World/Ground'))
                  if prim.GetTypeName() == 'Plane' and prim.HasAPI(UsdPhysics.CollisionAPI)]
        assert len(planes) == 1, 'Expected exactly one physical flat plane'
        scenes = [UsdPhysics.Scene(prim) for prim in get_current_stage().Traverse()
                  if prim.IsA(UsdPhysics.Scene)]
        assert len(scenes) == 1, 'Expected one native physics scene'
        assert abs(float(scenes[0].GetGravityMagnitudeAttr().Get())-9.81) < 1e-5
        assert tuple(scenes[0].GetGravityDirectionAttr().Get()) == (0.,0.,-1.)
        matrix = UsdGeom.Xformable(planes[0]).ComputeLocalToWorldTransform(Usd.TimeCode.Default())
        assert abs(matrix.ExtractTranslation()[2]) < 1e-8
        plane = UsdGeom.Plane(planes[0])
        assert str(plane.GetAxisAttr().Get()) == 'Z', 'Floor normal must be world Z'
        assert all(abs(matrix[2][i]-(1. if i==2 else 0.)) < 1e-8 for i in range(3))
        assert all(torch.equal(a,b) for a,b in zip(env.green_support_maps,audit.maps))
        frames = []
        runner.alg.eval_mode()
        for step in range(30 if probe else 1):
            obs = wrapped.get_observations()
            assert torch.equal(obs['policy'], obs['critic'][:,:166])
            force = torch.stack([env.scene[side+'_contact'].data.net_forces_w.torch[mapping,0]
                                 for side,mapping in zip(('left','right'),audit.maps)],1)
            h = robot.data.root_pos_w.torch[:,2]
            expected = support_features(h,force,robot.data.body_mass.torch.sum(-1)*9.81)
            assert torch.equal(expected,obs['critic'][:,166:])
            assert bool(torch.isfinite(obs['critic']).all())
            only_actor = TensorDict({'policy':obs['policy']},batch_size=[env.num_envs])
            with torch.inference_mode():
                action = runner.alg.actor(obs)
                assert tensor_error(action,runner.alg.actor(only_actor)) == 0.
            if probe:
                frames.append(dict(step=step,height_m=h.cpu().tolist(),force_w=force.cpu().tolist(),
                    weight_n=(robot.data.body_mass.torch.sum(-1)*9.81).cpu().tolist(),features=expected.cpu().tolist()))
                wrapped.step(action)
        result = dict(plane_path=str(planes[0].GetPath()), plane_world_z_m=0., gravity_m_s2=9.81,
                      pass_native=True,actor_dim=166,critic_dim=169,actor_only_input_error=0.,
                      native_feature_error=0.,contact_maps=[m.cpu().tolist() for m in audit.maps],
                      force_sample='latest post-step sensor update_period0; no history; reset rows from Lab sensor.reset')
        if probe:
            save('support-native-frames.json',frames)
        save('support-native-proof.json',result)
        return result
    finally:
        restore_rng(rng)
