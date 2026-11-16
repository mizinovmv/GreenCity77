"""Signed discrete work ledger for the single-axis, fixed-axle diagnostic ONLY.

Body damping is a velocity decay rate, not joint viscous torque per rad/s.
No coefficient is estimated here. Caller supplies independently read parameters.
Pre-step damping and torque use midpoint velocity for their discrete work.
A residual reports unmodelled dynamics/numerics; it is never forced to zero.
"""
import math


def step_energy(pre, post, torque, dt, body_inertia, armature, angular_damping):
    values = (pre, post, torque, dt, body_inertia, armature, angular_damping)
    if not all(math.isfinite(v) for v in values):
        raise ValueError('Nonfinite energy input')
    if dt <= 0 or body_inertia <= 0 or armature < 0 or angular_damping < 0:
        raise ValueError('Invalid timestep/inertia/passive rate')
    inertia = body_inertia + armature
    average = .5*(pre+post)
    passive_torque = -body_inertia*min(angular_damping, 1./dt)*pre
    motor_work = torque*average*dt
    passive_work = passive_torque*average*dt
    kinetic_delta = .5*inertia*(post-pre)*(post+pre)
    return dict(kinetic_delta_j=kinetic_delta, motor_work_j=motor_work,
        passive_work_j=passive_work, residual_j=kinetic_delta-motor_work-passive_work,
        impulse_residual_nm=inertia*(post-pre)/dt-torque-passive_torque)
