from types import SimpleNamespace
import pytest

torch = pytest.importorskip('torch')
from green_locomotion.shared_motor import attach_shared_motor
from green_locomotion.train_motion_balance import advantages


class ContactActor(torch.nn.Module):
    def forward(self, x, commands, feedback):
        return (x[:, :1] + commands[:, :1] + feedback[:, -1:]).expand(-1, 25)


def test_same_motor_handles_six_independent_contact_observations(tmp_path):
    count = 6
    x = torch.zeros(count, 117)
    actor = torch.jit.trace(ContactActor(), (x, torch.zeros(count, 2), torch.zeros(count, 50)))
    checkpoint = tmp_path / 'motor.pt'
    torch.jit.save(
        actor,
        str(checkpoint),
        _extra_files={'motions.npz': b'reference', 'feedback.json': '{"contact_feedback": true}'},
    )
    contact = torch.arange(count) / count
    field = lambda value: SimpleNamespace(torch=value)
    robot = SimpleNamespace(
        body_names=['pelvis_link'], data=SimpleNamespace(body_link_pos_w=field(torch.zeros(count, 1, 3)))
    )
    sensor = SimpleNamespace(
        find_bodies=lambda *a, **k: ([0, 1], None),
        data=SimpleNamespace(current_contact_time=field(torch.stack((torch.zeros(count), contact), 1))),
    )

    class Scene(dict):
        sensors = {'contact_forces': sensor}

    env = SimpleNamespace(device='cpu', scene=Scene(robot=robot))
    roles = [
        SimpleNamespace(route=SimpleNamespace(duty='football' if i == 3 else 'walk'), running=i == 5)
        for i in range(count)
    ]
    policy = SimpleNamespace(
        controller=SimpleNamespace(),
        motion_reference=SimpleNamespace(motor_feedback=torch.zeros(count, 48).numpy()),
    )
    library, info = attach_shared_motor(policy, env, roles, checkpoint)
    assert library == b'reference' and info['shared_motor_sha256'] == info['checkpoint_sha256']
    obs = torch.arange(count)[:, None].repeat(1, 116).float()
    result = policy.controller.inference(obs.numpy())
    expected = obs[:, 0] + contact + torch.tensor([0, 0, 0, 1, 0, 0])
    torch.testing.assert_close(torch.tensor(result), expected[:, None].expand(-1, 25))
    assert policy.shared_motor_steps == 1


def test_terminal_transition_blocks_advantage_leakage():
    reward = torch.tensor([[1.0], [2.0]])
    value = torch.zeros_like(reward)
    continuing = torch.tensor([[False], [True]])
    result = advantages(reward, value, continuing, torch.tensor([3.0]))
    assert result[0, 0] == 1.0
    assert result[1, 0].item() == pytest.approx(2 + 0.985 * 3.0)


def test_strike_and_standing_corrections_preserve_other_tasks():
    pytest.importorskip("scipy")
    from green_locomotion.fit_standing_motion import StandingMotor
    from green_locomotion.fit_strike_motion import StrikeMotor, reflect
    import numpy as np

    order = np.arange(39, dtype=float).reshape(3, 13)
    np.testing.assert_array_equal(reflect(reflect(order)), order)

    class Zero(torch.nn.Module):
        def forward(self, x, commands, feedback):
            return torch.zeros((len(x), 25))

    curves = torch.stack((torch.zeros(3, 25), torch.ones(3, 25)))
    model = StandingMotor(StrikeMotor(Zero(), curves, 1.0), torch.ones(12, 25), 0.5)
    x = torch.zeros(3, 117)
    f = torch.zeros(3, 65)
    f[0, 26] = 1
    f[0, 50:52] = torch.tensor([0.7, 1.0])
    f[1, -13] = 0.5
    f[1, -1] = 0.4
    actual = model(x, torch.zeros(3, 2), f)
    torch.testing.assert_close(actual, torch.tensor([1.0, 0.1, 0.0])[:, None].expand(-1, 25))


def test_stride_motor_masks_slow_rows_and_limits_the_support_leg():
    pytest.importorskip("scipy")
    from green_locomotion.fit_stride_motion import StrideMotor

    class Zero(torch.nn.Module):
        def forward(self, x, commands, feedback):
            return torch.zeros((len(x), 25))

    curve = torch.ones(8, 25)
    model = StrideMotor(Zero(), curve, 1.0)
    feedback = torch.zeros(3, 63)
    feedback[1:, 25] = 1.0
    feedback[[0, 2], 42] = 2.0
    feedback[2, 48] = 0.2
    actual = model(torch.zeros(3, 117), torch.zeros(3, 2), feedback)
    torch.testing.assert_close(actual[:2], torch.zeros(2, 25))
    expected = torch.ones(25)
    expected[[0, 3]] = 0.15
    torch.testing.assert_close(actual[2], expected)


def test_identified_strike_keeps_other_tasks_and_training_parameters_separate():
    pytest.importorskip('scipy')
    from green_locomotion.identify_strike_response import IdentifiedStrike

    class Zero(torch.nn.Module):
        def forward(self, x, commands, feedback):
            return torch.zeros((len(x), 25))

    fit = SimpleNamespace(actor=Zero(), curves=torch.ones(2, 4, 25))
    m = IdentifiedStrike(fit)
    x = torch.zeros(3, 117)
    command = torch.zeros(3, 2)
    f = torch.zeros(3, 52)
    f[:, 50] = torch.tensor([0.0, 1.0, 0.0])
    f[:, 51] = torch.tensor([0.0, 1.0, 0.0])
    f[:2, 26] = 1.0
    coefficients = torch.arange(1.0, 9.0)
    m.coefficients.copy_(coefficients)
    deployed = m(x, command, f)
    experiments = m(x, command, torch.cat((f, coefficients.expand(3, -1)), 1))
    torch.testing.assert_close(deployed, experiments)
    assert deployed[0, 13] == 1 and deployed[0, 18] == 2
    assert deployed[1, 18] == 5 and deployed[1, 13] == 6
    torch.testing.assert_close(deployed[2], torch.zeros(25))


def test_spatial_mirroring_reverses_kicking_foot_and_preserves_vertical_motion():
    pytest.importorskip('scipy')
    import numpy as np
    from green_locomotion.fit_strike_motion import mirror_spatial, spatial_pose

    points = np.random.default_rng(711).normal(size=(12, 6, 2, 3))
    row = spatial_pose(points)
    stride = np.zeros((len(row), 2))
    mirrored = mirror_spatial(row, stride)
    np.testing.assert_allclose(mirrored[:, 12:15], row[:, 15:18] * [1, -1, 1])
    np.testing.assert_allclose(mirror_spatial(mirrored, stride), row)
    np.testing.assert_allclose(spatial_pose(points * 2.1 + [3.0, -5.0, 4.0]), row)
