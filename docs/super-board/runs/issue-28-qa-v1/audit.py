"""Independent QA replay of retained native evidence; no simulator or product imports.

Usage: python3 audit.py RAW_ROOT REPO CONVERTED_URDF
Raw traces and robot assets stay outside Git. Assertions fail closed.
"""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET

import numpy as np


def load(path):
    return json.loads(path.read_text())


def trace(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def close(actual, expected, atol=1e-6, rtol=1e-5):
    np.testing.assert_allclose(actual, expected, atol=atol, rtol=rtol)


def torque(command, speed):
    # Independent SI piecewise envelope, not Motor.limit or WheelMotor.
    speed = np.asarray(speed)
    drive = 30 * np.maximum(0, 1 - np.abs(speed) / 20)
    positive_cap = np.where(speed >= 0, drive, 30)
    negative_cap = np.where(speed <= 0, drive, 30)
    return np.minimum(positive_cap, np.maximum(-negative_cap, command))


def rotation(rpy):
    r, p, y = rpy
    cr, cp, cy = np.cos([r, p, y])
    sr, sp, sy = np.sin([r, p, y])
    return np.array([[cy*cp, cy*sp*sr-sy*cr, cy*sp*cr+sy*sr],
                     [sy*cp, sy*sp*sr+cy*cr, sy*sp*cr-cy*sr],
                     [-sp, cp*sr, cp*cr]])


def model_audit(d, source):
    m = load(d / 'native-model.json')
    assert not m['is_fixed_base']
    assert len(m['bodies']) == 110 and len(m['joints']) == 55
    b = {k: np.asarray(v) for k, v in m['buffers'].items()}
    for link in source.findall('link'):
        inertial = link.find('inertial')
        if inertial is None:
            continue
        i = m['bodies'].index(link.get('name'))
        close(b['body_mass'][:, i], float(inertial.find('mass').get('value')), rtol=1e-4)
        origin = inertial.find('origin')
        close(b['body_com_pose_b'][:, i, :3],
              np.broadcast_to([float(v) for v in origin.get('xyz', '0 0 0').split()],
                              b['body_com_pose_b'][:, i, :3].shape))
        v = inertial.find('inertia').attrib
        tensor = np.array([[float(v['i' + min(a, c) + max(a, c)]) for c in 'xyz'] for a in 'xyz'])
        rot = rotation([float(v) for v in origin.get('rpy', '0 0 0').split()])
        expected = rot @ tensor @ rot.T
        close(b['body_inertia'][:, i].reshape(-1, 3, 3),
              np.broadcast_to(expected, (len(b['body_mass']), 3, 3)), atol=1e-7, rtol=1e-3)
    for j in source.findall('joint'):
        if j.get('type') == 'fixed':
            continue
        i = m['joints'].index(j.get('name'))
        expected = [float(j.find('limit').get(k)) for k in ('lower', 'upper')]
        close(b['joint_pos_limits'][:, i], np.broadcast_to(expected, b['joint_pos_limits'][:, i].shape))
    for side in ('left', 'right'):
        for suffix, mass, diagonal in (('wheel', 2, [.0168, .0324, .0168]),
                                      ('wheel_adapter', .5, [.0028083333333, .0026708333333, .0002708333333])):
            i = m['bodies'].index(side + '_' + suffix)
            close(b['body_mass'][:, i], mass)
            close(b['body_com_pose_b'][:, i, :3], 0)
            close(b['body_inertia'][:, i].reshape(-1, 3, 3),
                  np.broadcast_to(np.diag(diagonal), (len(b['body_mass']), 3, 3)))
        i = m['joints'].index(side + '_wheel_joint')
        assert (b['joint_pos_limits'][:, i, 0] < -1e6).all()
        assert (b['joint_pos_limits'][:, i, 1] > 1e6).all()
        close(b['joint_effort_limits'][:, i], 30)
        close(b['joint_vel_limits'][:, i], 20)
    return {'bodies': 110, 'dofs': 55, 'mass_kg': b['body_mass'].sum(axis=1).tolist()}


def run_audit(d, repo, source):
    assert (d / 'exit.status').read_text().strip() == '0'
    binding = load(d / 'final-head-verification.json')
    for name, sha in binding['sources'].items():
        assert hashlib.sha256((repo / name).read_bytes()).hexdigest() == sha, name
        assert hashlib.sha256((d / 'source' / name).read_bytes()).hexdigest() == sha, name
    assert len(binding['sources']) == 19
    rows = trace(d / 'trace.jsonl')
    result = load(d / 'result.json')
    assert result['steps'] == len(rows) == 683 and result['execution_error'] is None
    model = model_audit(d, source)
    reset = load(d / 'selected-reset.json')
    assert len(reset['before']) == len(reset['after']) == 13
    for k, before in reset['before'].items():
        a, b = np.asarray(before), np.asarray(reset['after'][k])
        assert a.shape == b.shape
        assert np.array_equal(a[1:] if a.ndim else a, b[1:] if b.ndim else b), k
    counts = np.zeros_like(rows[0]['q_rad'], dtype=int)
    energy = np.zeros_like(rows[0]['q_rad'], dtype=float)
    bench_energy = np.zeros_like(rows[0]['bench_pre_speed_rad_s'], dtype=float)
    stats = [[[] for _ in range(2)] for _ in counts]
    max_slip_error = 0.
    for step, row in enumerate(rows):
        assert row['step'] == step
        close(row['time_s'], (step + 1) / 1000)
        velocity = np.asarray(row['wheel_velocity_w'])
        # Reconstruct axle from recorded native xyzw quaternion.
        q = np.asarray(row['wheel_pose'])[..., 3:]
        x, y, z, w = np.moveaxis(q, -1, 0)
        axle = np.stack([2*(x*y-z*w), 1-2*(x*x+z*z), 2*(y*z+x*w)], -1)
        close(axle, row['axle_w'])
        down = np.zeros_like(axle); down[..., 2] = -1
        radial = down + axle[..., 2:] * axle
        radial /= np.linalg.norm(radial, axis=-1, keepdims=True)
        offset = .18 * radial - .03 * np.sign(axle[..., 2:]) * axle
        close(offset, row['contact_offset_w'])
        slip = (velocity[..., :3] + np.cross(velocity[..., 3:], offset))[..., :2]
        close(slip, row['slip_m_s'], atol=2e-6)
        max_slip_error = max(max_slip_error, float(np.max(abs(slip - row['slip_m_s']))))
        speed = np.linalg.norm(velocity[..., :2], axis=-1)
        slip_speed = np.linalg.norm(slip, axis=-1)
        fz = np.asarray(row['force_vector_w_n'])[..., 2]
        valid = (fz > 5) & (speed > .02) & (slip_speed < .5*speed) & (abs(axle[..., 2]) < .1)
        counts += valid
        for e, wheel in np.argwhere(valid):
            stats[e][wheel].append([speed[e, wheel], fz[e, wheel], slip_speed[e, wheel]/speed[e, wheel], row['q_rad'][e][wheel]])
        for prefix in ('', 'bench_'):
            before = np.asarray(row[prefix + 'pre_speed_rad_s'])
            command = row[prefix + 'command_nm']
            applied = np.asarray(row[prefix + 'applied_nm'])
            close(applied, torque(command, before), atol=1e-5)
            power = applied * before
            close(power, row[prefix + 'power_w'])
            assert np.max(power) <= 150.001
            accum = energy if not prefix else bench_energy
            accum += power / 1000
            close(accum, row[prefix + 'mechanical_energy_j'], atol=2e-4)
        assert np.isfinite(velocity).all() and np.isfinite(row['root_pose']).all()
    assert (counts > 10).all()
    assert counts.tolist() == result['rolling_samples']
    close(rows[19]['bench_speed_rad_s'], .002/.0324, atol=.001, rtol=.05)
    assert (np.asarray(rows[149]['bench_speed_rad_s']) > 18).all()
    assert (np.asarray(rows[149]['bench_speed_rad_s']) <= 20.001).all()
    assert (np.asarray(rows[300]['bench_speed_rad_s']) < -18).all()
    assert all(o['terminal'] == 'untrained_fall' for o in result['outcomes'])
    assert all(v > .3 for v in result['root_drop_m'])
    contacts = load(d / 'contact-settings.json')
    ground = {k: v for k, v in contacts['collision_prims'].items() if k.startswith('/World/Ground/')}
    assert len(ground) == 1 and next(iter(ground.values()))['type'] == 'Plane'
    assert all('Robot/' in k for k in load(d / 'joint-frames.json'))
    return dict(model, steps=len(rows), source_files=19, reset_fields=13,
                rolling=counts.tolist(), max_slip_recompute_error=max_slip_error,
                wheel_statistics=[[{'median_speed_m_s': float(np.median(np.array(s)[:, 0])),
                                    'median_fz_n': float(np.median(np.array(s)[:, 1])),
                                    'median_slip_ratio': float(np.median(np.array(s)[:, 2])),
                                    'loaded_q_range_rad': [s[0][3], s[-1][3]]} for s in env] for env in stats],
                impulse_rad_s=rows[19]['bench_speed_rad_s'], outcomes=result['outcomes'])


def main():
    raw, repo, urdf = map(Path, sys.argv[1:])
    source = ET.parse(urdf).getroot()
    assert hashlib.sha256(urdf.read_bytes()).hexdigest() == 'f7a8e1b4b0c7dfaca6553fc3051f92fef4f5a258c4381cca0438d1603c1086f2'
    output = {name: run_audit(raw / name, repo, source) for name in ('v15-final-two', 'v16-final-one')}
    old = trace(raw / 'v9/trace.jsonl')
    for name, index in (('v11-plus', 0), ('v12-minus', 1)):
        single = trace(raw / name / 'trace.jsonl')
        for a, b in zip(old, single):
            for key in ('wheel_pose', 'q_rad', 'force_n', 'wheel_velocity_w'):
                assert np.array_equal(a[key][index], b[key][0]), (name, key)
        output[name] = {'exact_common_steps': min(len(old), len(single))}
    print(json.dumps(output, indent=2))


if __name__ == '__main__':
    main()
