"""Test exact PPO update replay on a fixed rollout, not PhysX mid-contact replay."""
import copy
import random
import numpy as np
import torch


def validate_contract(info, expected):
    legacy = dict(version=1, stage='stand', control_dt=.01)
    if (info or {}).get('training_contract', legacy) != expected:
        raise ValueError('Incompatible checkpoint observation/action/reward/termination contract')


def load_compatible(runner, path, expected):
    """Reject changed action semantics BEFORE RSL mutates models or optimizer."""
    checkpoint = torch.load(path, weights_only=False, map_location='cpu')
    validate_contract(checkpoint.get('infos'), expected)
    del checkpoint
    return runner.load(path)


def algorithm_change(previous, requested, allow_entropy_change=False):
    """Fail closed on silent algorithm drift; the one declared pilot changes entropy only."""
    if previous is None:
        raise ValueError('Missing parent algorithm configuration provenance')
    changed = {key: dict(before=previous.get(key), after=requested.get(key))
               for key in previous.keys() | requested.keys() if previous.get(key) != requested.get(key)}
    permitted = {'entropy_coef': dict(before=.005, after=0.)}
    if changed and (not allow_entropy_change or changed != permitted):
        raise ValueError(f'Undeclared algorithm configuration change: {changed}')
    return dict(changed=changed, semantics='controlled algorithm intervention' if changed else 'same algorithm configuration',
                optimizer='restore complete Adam moments/step/adaptive LR; no reset',
                physics='new seeded episodes; no PhysX contact-cache restore')


def transfer_actor(algorithm, checkpoint, expected, requested_algorithm):
    """RSL 5.5.1 selective load: same obs/actions, changed reward, fresh value/Adam."""
    info = checkpoint['infos']
    previous = info['training_contract']
    if previous != dict(version=2, stage='stand', control_dt=.01) or expected != dict(
            version=3, stage='stand', control_dt=.01):
        raise ValueError('Only declared reward-v2 to lateral-balance-v3 actor transfer is supported')
    algorithm_change(info['algorithm_config'], requested_algorithm)
    if algorithm.optimizer.state_dict()['state']:
        raise ValueError('Actor transfer requires fresh optimizer; cannot silently discard live moments')
    fresh_value = {k: v.detach().clone() for k, v in algorithm.critic.named_parameters()}
    algorithm.load(checkpoint, {'actor': True}, True)
    # Observation statistics still describe the same physical inputs, unlike V(s).
    normalization = {k.removeprefix('obs_normalizer.'): v for k, v in
                     checkpoint['critic_state_dict'].items() if k.startswith('obs_normalizer.')}
    algorithm.critic.obs_normalizer.load_state_dict(normalization, strict=True)
    groups = checkpoint['optimizer_state_dict']['param_groups']
    rates = {group['lr'] for group in groups}
    if len(rates) != 1:
        raise ValueError('Ambiguous parent adaptive learning rate')
    algorithm.learning_rate = rates.pop()
    for group in algorithm.optimizer.param_groups:
        group['lr'] = algorithm.learning_rate
    assert tensor_error(checkpoint['actor_state_dict'], algorithm.actor.state_dict()) == 0.
    assert tensor_error(fresh_value, dict(algorithm.critic.named_parameters())) == 0.
    assert not algorithm.optimizer.state_dict()['state']
    return dict(changed_contract=dict(before=previous, after=expected), changed_algorithm={},
        semantics='actor transfer for changed reward, NOT exact resume',
        actor='all matching actor weights, Gaussian std and observation normalization exact',
        critic='fresh seeded value parameters; retain only input normalization statistics',
        optimizer='fresh shared Adam for actor and critic; inherit parent adaptive LR, discard old moments/steps',
        iteration='new objective starts at 0; parent effective iteration retained as provenance',
        parent_iteration=checkpoint['iter'], learning_rate=algorithm.learning_rate,
        physics='new seeded episodes, no PhysX contact-cache restore')


def rng_state():
    return dict(python=random.getstate(), numpy=np.random.get_state(), torch=torch.get_rng_state(),
                cuda=torch.cuda.get_rng_state_all())


def restore_rng(state):
    random.setstate(state['python']); np.random.set_state(state['numpy'])
    # A checkpoint's map_location may move these byte tensors with the model.
    # PyTorch's CPU generator and CUDA generator setters consume CPU RNG bytes.
    torch.set_rng_state(state['torch'].cpu())
    torch.cuda.set_rng_state_all([value.cpu() for value in state['cuda']])


def tensor_error(left, right):
    if isinstance(left, torch.Tensor):
        assert left.shape == right.shape
        assert bool(torch.isfinite(left).all() & torch.isfinite(right).all()), 'Nonfinite saved training state'
        return float((left-right).abs().max()) if left.numel() else 0.
    if isinstance(left, dict):
        assert left.keys() == right.keys()
        return max((tensor_error(left[k], right[k]) for k in left), default=0.)
    if isinstance(left, (tuple, list)):
        assert len(left) == len(right)
        return max((tensor_error(a, b) for a, b in zip(left, right)), default=0.)
    assert left == right
    return 0.


def verify_update_replay(algorithm, update):
    """Two genuine native PPO updates from identical saved model/Adam/RNG/storage."""
    state = copy.deepcopy(algorithm.save())
    storage = copy.deepcopy(algorithm.storage)
    rng = rng_state()
    first_loss = update()
    first_state = copy.deepcopy(algorithm.save())
    first_rng = rng_state()
    algorithm.load(state, None, True)
    algorithm.storage = copy.deepcopy(storage)
    restore_rng(rng)
    second_loss = update()
    error = tensor_error(first_state, algorithm.save())
    assert error <= 1e-6, f'PPO update replay drift: {error}'
    assert torch.equal(first_rng['torch'], torch.get_rng_state())
    assert all(torch.equal(a, b) for a, b in zip(first_rng['cuda'], torch.cuda.get_rng_state_all()))
    return second_loss, {'pass': True, 'max_state_error': error, 'first_loss': first_loss,
        'second_loss': second_loss, 'scope': 'fixed-rollout optimizer replay with model/Adam/RNG/storage; new episode on process resume'}
