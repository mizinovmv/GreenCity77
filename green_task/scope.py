"""Closed owned-controller scope; vendor solver and immutable reviewed files are trusted."""
import dataclasses
import hashlib
import inspect
import json
from pathlib import Path


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def callable_id(value):
    function = getattr(value, '__func__', value)
    if not (inspect.isfunction(function) or inspect.ismethod(function) or inspect.isclass(function)):
        function = type(value).__call__
    try:
        path = inspect.getsourcefile(function)
    except TypeError:
        path = None
    return dict(name=function.__module__ + '.' + function.__qualname__,
                file=path, sha256=hashlib.sha256(Path(path).read_bytes()).hexdigest() if path else None)


def callback_inventory(env):
    """Freeze reachable configured callbacks, including owned bound-callable settings."""
    result, seen = [], set()
    def visit(value, location):
        if id(value) in seen:
            return
        seen.add(id(value))
        if callable(value):
            descriptor = callable_id(value)
            owner = getattr(value, '__self__', None)
            if owner is not None and type(owner).__module__.startswith('green_task.'):
                descriptor['settings'] = {k: callable_id(v) if callable(v) else v for k, v in vars(owner).items()}
            result.append((location, descriptor))
        elif dataclasses.is_dataclass(value) and not isinstance(value, type):
            for field in dataclasses.fields(value):
                visit(getattr(value, field.name), location + '.' + field.name)
        elif isinstance(value, dict):
            for key, child in value.items():
                visit(child, location + '.' + str(key))
        elif isinstance(value, (tuple, list)):
            for index, child in enumerate(value):
                visit(child, location + '.' + str(index))
    for name in ('actions', 'observations', 'events', 'terminations', 'rewards', 'commands', 'curriculum', 'recorders', 'task_progress'):
        visit(getattr(env.cfg, name, None), name)
    return result


class SealedMLPPort:
    """Pure fixed MLP receives tensors and returns finite bounded joint targets only.

    No environment, USD, native handles, arbitrary callables, hooks or custom
    modules are accepted. The owned driver retains the environment separately.
    Independent QA must match the model digest and exact driver/callback sources.
    """
    def __init__(self, network, lower, upper):
        import torch
        self.network = network.eval()
        assert type(lower) is torch.Tensor and type(upper) is torch.Tensor
        self.lower, self.upper = lower.detach().clone(), upper.detach().clone()
        assert self.lower.ndim == 1 and self.lower.shape == self.upper.shape
        assert torch.isfinite(self.lower).all() and torch.isfinite(self.upper).all()
        assert (self.lower < self.upper).all()
        self.initial_digest = self.fingerprint()

    def fingerprint(self):
        import torch
        allowed = {torch.nn.Sequential: set(), torch.nn.Linear: {'in_features', 'out_features'},
                   torch.nn.Tanh: set(), torch.nn.ELU: {'alpha', 'inplace'}, torch.nn.ReLU: {'inplace'}}
        base = set(vars(torch.nn.Module()))
        assert not any(v for k, v in vars(torch.nn.modules.module).items() if k.startswith('_global_') and 'hook' in k), 'Global controller hooks forbidden'
        topology = []
        for module in self.network.modules():
            assert type(module) in allowed, 'Unreviewed/custom controller module'
            assert set(vars(module)) <= base | allowed[type(module)], 'Controller carries extra capabilities'
            assert not any(v for k, v in vars(module).items() if 'hook' in k), 'Controller hooks forbidden'
            assert not module.training
            assert all(type(p) in (torch.Tensor, torch.nn.Parameter) for p in module.parameters(recurse=False))
            assert all(type(b) is torch.Tensor for b in module.buffers(recurse=False))
            topology.append((type(module).__name__, callable_id(type(module).forward),
                             {k: getattr(module, k) for k in allowed[type(module)]}))
        state = {name: hashlib.sha256(value.detach().cpu().contiguous().numpy().tobytes()).hexdigest()
                 for name, value in self.network.state_dict().items()}
        return digest(dict(topology=topology, weights=state,
                           lower=self.lower.cpu().tolist(), upper=self.upper.cpu().tolist()))

    def targets(self, observation):
        import torch
        assert self.fingerprint() == self.initial_digest, 'Controller or bounds changed'
        assert type(observation) is torch.Tensor and torch.isfinite(observation).all()
        with torch.inference_mode():
            targets = self.network(observation.detach().clone())
        assert targets.shape[-1] == self.lower.numel() and torch.isfinite(targets).all()
        assert ((targets >= self.lower) & (targets <= self.upper)).all(), 'Out-of-bounds joint targets'
        return targets


class ClosedScopeCertificate:
    """Validate an explicit reviewed manifest against the deployed reachable boundary.

    No manifest is generated/approved implicitly. It must pin sources, callback
    inventory, enabled extension versions, joint graph, native body/DOF/action
    maps, hand/tool actor maps, native gripper inventory and the pure MLP digest.
    Unknown entries or edits invalidate coverage. This is NOT a global SDK audit.
    A positive contact/separation/native-grasp probe remains mandatory in QA.
    """
    def __init__(self, manifest, env, stage, guard, port, probe):
        self.expected = json.loads(json.dumps(manifest))
        self.env, self.stage, self.guard, self.port, self.probe = env, stage, guard, port, probe
        assert self.expected.get('schema') == 1
        assert self.expected.get('trust') == 'pinned_vendor_solver_and_immutable_files'
        assert self.expected.get('contact_reporting_reviewed') is True
        assert self.expected.get('source_sha256'), 'Explicit reviewed sources required'
        self.expected_digest = digest(self.expected)
        self.errors = []

    def inventory(self):
        import omni.kit.app
        import importlib.metadata
        from pxr import UsdPhysics
        manager = omni.kit.app.get_app().get_extension_manager()
        extensions = sorted((e['id'] for e in manager.get_extensions() if manager.is_extension_enabled(e['id'])))
        joints, grippers = [], []
        for prim in self.stage.Traverse():
            if prim.IsA(UsdPhysics.Joint):
                joints.append((str(prim.GetPath()), prim.GetTypeName(),
                    [(a.GetName(), repr(a.Get())) for a in prim.GetAttributes() if a.GetName().startswith('physics:')],
                    [(r.GetName(), [str(p) for p in r.GetTargets()]) for r in prim.GetRelationships()]))
            if any('SurfaceGripper' in s for s in prim.GetAppliedSchemas()) or 'SurfaceGripper' in prim.GetTypeName():
                grippers.append(str(prim.GetPath()))
        maps = {name: dict(bodies=list(self.env.scene[name].body_names),
            joints=list(getattr(self.env.scene[name], 'joint_names', []))) for name in ('robot', *self.probe.scene_names, 'crate', 'workbench')}
        assert len(maps['robot']['bodies']) == 106 and len(maps['robot']['joints']) == 53
        assert self.env.action_manager.total_action_dim == 41
        return dict(extensions=extensions, callbacks=callback_inventory(self.env), joint_graph=digest(joints),
            native_maps=maps, action_dim=41, step_dt=float(self.env.step_dt),
            hand_actors={str(i): sorted(p) for i, p in self.probe.hands.items()},
            tool_actors={str(i): {p: sorted(a) for p, a in tools.items()} for i, tools in self.probe.tools.items()},
            grippers=sorted(grippers), guard_entrypoints=sorted(self.guard.coverage),
            controller=self.port.fingerprint(),
            versions={p: importlib.metadata.version(p) for p in ('isaaclab', 'isaacsim', 'torch')})

    def valid(self, env):
        try:
            assert env is self.env
            assert digest(self.expected) == self.expected_digest, 'Scope manifest changed'
            assert all(getattr(owner, name) is wrapped for owner, name, wrapped in self.guard.wrappers), 'Guard hook replaced'
            for path, expected in self.expected['source_sha256'].items():
                assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == expected, 'Reviewed source changed'
            actual = self.inventory()
            assert digest(actual) == digest(self.expected['inventory']), 'Unreviewed runtime/callback/graph inventory'
            assert actual['controller'] == self.port.initial_digest
            assert actual['grippers'] == sorted(self.probe.grippers)
            return True
        except (AssertionError, ValueError, TypeError, KeyError, OSError, AttributeError, ImportError) as error:
            self.errors.append(str(error))
            return False


class OwnedJointDriver:
    """Trusted env owner; the pure MLP port receives only copied observations."""
    def __init__(self, env, port, certificate):
        from green_task.observations import tensor
        self.env, self.port, self.certificate = env, port, certificate
        assert list(env.action_manager.active_terms) == ['joints']
        self.term = env.action_manager.get_term('joints')
        assert self.term.cfg.asset_name == 'robot' and env.action_manager.total_action_dim == 41
        limits = tensor(env.scene['robot'].data.joint_pos_limits)[:, self.term._joint_ids]
        assert (port.lower >= limits[:, :, 0]).all() and (port.upper <= limits[:, :, 1]).all()
        assert certificate.port is port and certificate.env is env

    def step(self, observation):
        from green_task.observations import tensor
        import torch
        assert self.certificate.valid(self.env), 'Uncertified execution boundary'
        targets = self.port.targets(observation)
        scale, offset = tensor(self.term._scale), tensor(self.term._offset)
        actions = (targets - offset) / scale
        assert torch.isfinite(actions).all()
        result = self.env.step(actions)
        assert self.certificate.valid(self.env), 'Boundary changed during rollout'
        return result
