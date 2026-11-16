"""Test exact PPO update replay on a fixed rollout, not PhysX mid-contact replay."""
import copy
import random
import numpy as np
import torch


def validate_contract(info, expected):
    legacy = dict(version=1, stage='stand', control_dt=.01)
    if (info or {}).get('training_contract', legacy) != expected:
        raise ValueError('Incompatible checkpoint observation/action/reward/termination contract')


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


def rng_state():
    return dict(python=random.getstate(), numpy=np.random.get_state(), torch=torch.get_rng_state(),
                cuda=torch.cuda.get_rng_state_all())


def restore_rng(state):
    random.setstate(state['python']); np.random.set_state(state['numpy'])
    torch.set_rng_state(state['torch']); torch.cuda.set_rng_state_all(state['cuda'])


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
