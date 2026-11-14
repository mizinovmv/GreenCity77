"""Bounded read-only audit of the existing robot drive views, never an SDK sandbox."""
from pxr import UsdPhysics


def _values(value):
    if hasattr(value, 'torch'):
        value = value.torch
    if hasattr(value, 'numpy'):
        value = value.cpu().numpy() if hasattr(value, 'cpu') else value.numpy()
    return value.tolist() if hasattr(value, 'tolist') else str(value)


def drive_audit(robot, stage):
    view = robot.root_view
    result = dict(public_joints=list(robot.joint_names), backend_joints=list(robot.backend_joint_names),
        has_joint_ordering=bool(robot.data.has_joint_ordering),
        has_newton_actuators=bool(getattr(robot, '_has_newton_actuators', False)),
        has_implicit_actuators=bool(getattr(robot, '_has_implicit_actuators', False)), native={}, groups={}, usd={})
    assert set(result['public_joints']) == set(result['backend_joints'])
    result['public_to_backend'] = [result['backend_joints'].index(n) for n in result['public_joints']]
    result['backend_joint_paths'] = list(view.dof_paths[0])
    for name in ('get_dof_stiffnesses','get_dof_dampings','get_dof_max_forces',
                 'get_dof_max_velocities','get_dof_armatures','get_dof_drive_types','get_dof_actuation_forces'):
        getter = getattr(view, name, None)
        result['native'][name] = _values(getter()) if getter else 'unsupported interface'
    result['native_in_public_order'] = {}
    for name, values in result['native'].items():
        if isinstance(values, list) and values and isinstance(values[0], list) and len(values[0]) == len(result['backend_joints']):
            result['native_in_public_order'][name] = [[row[i] for i in result['public_to_backend']] for row in values]
    for name, group in robot.actuators.items():
        result['groups'][name] = dict(type=type(group).__module__+'.'+type(group).__name__,
            implicit=bool(group.is_implicit_model), joint_names=list(group.joint_names),
            configured={k: repr(getattr(group.cfg,k,None)) for k in
                ('stiffness','damping','effort_limit_sim','velocity_limit_sim','armature')},
            stiffness=_values(group.stiffness), damping=_values(group.damping))
    for prim in stage.Traverse():
        if prim.IsA(UsdPhysics.Joint) and '/Robot/' in str(prim.GetPath()):
            result['usd'][str(prim.GetPath())] = dict(schemas=prim.GetAppliedSchemas(),
                attributes={a.GetName(): repr(a.Get()) for a in prim.GetAttributes()
                    if a.GetName().startswith(('drive:', 'newton:'))})
    matrix = robot.data.mass_matrix.torch
    result['mass_matrix_shape'] = list(matrix.shape)
    result['mass_matrix_diagonal'] = matrix.diagonal(dim1=-2,dim2=-1).cpu().tolist()
    return result
