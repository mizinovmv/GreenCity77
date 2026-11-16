"""Opt-in reference controller parameters, NOT new motor/hardware ratings.

The physical WheelMotor envelope is always applied after this P controller.
No integrator or stored controller state: saturation cannot accumulate windup.
"""
import torch

REFERENCE_BOUND = 20.  # rad/s; accepted physical no-load speed
TRACKING_GAIN = .648  # N*m*s/rad; I_axis=.0324 kg*m² / chosen .05 s


def speed_reference(actions):
    if not bool(torch.isfinite(actions).all()):
        raise ValueError('Nonfinite wheel speed action')
    return actions.clamp(-1., 1.) * REFERENCE_BOUND


def velocity_effort(reference, speed):
    if not bool(torch.isfinite(reference).all() & torch.isfinite(speed).all()):
        raise ValueError('Nonfinite wheel reference/state')
    if bool((reference.abs() > REFERENCE_BOUND).any()):
        raise ValueError('Wheel reference exceeds declared bound')
    return TRACKING_GAIN * (reference - speed)


def training_contract(version, stage, control_dt, wheel_control):
    contract = dict(version=version, stage=stage, control_dt=control_dt)
    if wheel_control == 'velocity-v1':
        contract['wheel_control'] = dict(interface='bounded-speed-reference-v1',
            bound_rad_s=REFERENCE_BOUND, gain_nm_s_rad=TRACKING_GAIN,
            feedback_dt_s=.001, regulator='P; explicit WheelMotor torque envelope')
    elif wheel_control != 'torque':
        raise ValueError('Unknown wheel action contract')
    return contract
