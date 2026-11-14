"""Command feasibility for complete mimic chains; immutable asset limits stay intact."""
from math import isfinite


def feasible_leader_limits(source):
    joints = {j.get('name'): j for j in source.findall('joint') if j.get('type') != 'fixed'}
    composed, visiting = {}, set()
    def resolve(name):
        if name in composed:
            return composed[name]
        if name not in joints or name in visiting:
            raise ValueError('Unknown/cyclic mimic dependency: ' + name)
        visiting.add(name)
        mimic = joints[name].find('mimic')
        if mimic is None:
            value = name, 1., 0.
        else:
            leader, a, b = resolve(mimic.get('joint'))
            scale, offset = float(mimic.get('multiplier', 1)), float(mimic.get('offset', 0))
            value = leader, scale*a, scale*b+offset
        visiting.remove(name)
        if not all(isfinite(v) for v in value[1:]):
            raise ValueError('Nonfinite composed mimic relation')
        composed[name] = value
        return value
    result = {}
    for name, joint in joints.items():
        leader, a, b = resolve(name)
        limit = joint.find('limit')
        lo, hi = float(limit.get('lower')), float(limit.get('upper'))
        if not all(isfinite(v) for v in (lo, hi)) or lo > hi:
            raise ValueError('Invalid native joint bounds')
        if a == 0:
            if not lo <= b <= hi:
                raise ValueError('Infeasible constant mimic')
            continue
        lower, upper = sorted(((lo-b)/a, (hi-b)/a))
        old = result.get(leader, (float('-inf'), float('inf')))
        result[leader] = max(old[0], lower), min(old[1], upper)
    if any(lo > hi for lo, hi in result.values()):
        raise ValueError('Empty mimic command intersection')
    return result


def inward_command_bounds(native, names, feasible):
    """Round to representable bounds inside both native and recursive intervals."""
    import torch
    result = native.detach().clone()
    for i, name in enumerate(names):
        lo, hi = max(float(native[i,0]), feasible[name][0]), min(float(native[i,1]), feasible[name][1])
        result[i,0], result[i,1] = lo, hi
        if float(result[i,0]) < lo:
            result[i,0] = torch.nextafter(result[i,0], torch.full_like(result[i,0], float('inf')))
        if float(result[i,1]) > hi:
            result[i,1] = torch.nextafter(result[i,1], torch.full_like(result[i,1], float('-inf')))
        if not result[i,0] < result[i,1]:
            raise ValueError('No representable command interval: ' + name)
    return result
