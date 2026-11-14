"""Own candidate adds controller-entrypoint identity to original checks; no cache."""
from collections import defaultdict
from time import perf_counter
import hashlib
import marshal
from types import FunctionType
from green_task.scope import ClosedScopeCertificate, callable_id

TIMINGS = defaultdict(lambda: dict(calls=0, seconds=0.))


def measured(name, function, *args, **kwargs):
    started = perf_counter()
    try:
        return function(*args, **kwargs)
    finally:
        TIMINGS[name]['calls'] += 1
        TIMINGS[name]['seconds'] += perf_counter() - started


def step_with_targets(driver, observation):
    """Use the checked invocation once; retain the targets actually processed by Lab."""
    from green_task.observations import tensor
    result = driver.step(observation)
    return result, tensor(driver.term.processed_actions).detach().clone()


def controller_entrypoints(port):
    from green_task.scope import SealedMLPPort
    from green_probe.ik import SealedIKPort
    assert type(port) in (SealedMLPPort,SealedIKPort), 'Unknown controller class'
    namespace = vars(type(port))
    assert not {'__getattribute__','__getattr__'} & namespace.keys()
    names = ('targets','fingerprint')
    methods = {}
    for name in names:
        function = namespace[name]
        assert type(function) is FunctionType and function.__closure__ is None
        assert function.__defaults__ is None and function.__kwdefaults__ is None
        methods[name] = dict(source=callable_id(function),bytecode_sha256=hashlib.sha256(marshal.dumps(function.__code__)).hexdigest())
    return dict(type=type(port).__module__+'.'+type(port).__qualname__,
        methods=methods, instance_overrides=sorted(n for n in names if n in object.__getattribute__(port,'__dict__')))


def candidate_inventory(owner):
    from green_probe.capture import capture_inventory
    entries = controller_entrypoints(owner.port)
    values = ClosedScopeCertificate.inventory(owner)
    values['controller_entrypoints'] = entries
    values['capture'] = capture_inventory(owner.env,owner.stage)
    return values


class ProfiledCertificate(ClosedScopeCertificate):
    def inventory(self):
        return measured('certificate.inventory', candidate_inventory, self)

    def valid(self, env):
        try:
            unchanged = controller_entrypoints(self.port) == self.expected['inventory']['controller_entrypoints']
        except (AssertionError,KeyError,TypeError,AttributeError,ValueError,OSError):
            unchanged = False
        if not unchanged:
            self.errors.append('Controller entrypoint replaced')
            return False  # Do not invoke an unreviewed replacement fingerprint/target.
        return measured('certificate.valid', super().valid, env)
