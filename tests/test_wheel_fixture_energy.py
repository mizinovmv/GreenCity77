"""Energy ledger accepts independently specified inertia and passive rates."""
import math
import unittest
from green_wheels.fixture_energy import step_energy


class EnergyTests(unittest.TestCase):
    def test_coast_includes_body_damping_and_rotor_energy(self):
        # Ibody=2, armature=3; rate=.5 gives impulse -1 at u=2.
        # h=.1 => v=1.96, delta K=-.396, passive work=-.396.
        result = step_energy(2., 1.96, 0., .1, 2., 3., .5)
        self.assertAlmostEqual(result['kinetic_delta_j'], -.396)
        self.assertAlmostEqual(result['passive_work_j'], -.396)
        self.assertAlmostEqual(result['residual_j'], 0.)
        self.assertGreater(abs(step_energy(2., 1.96, 0., .1, 2., 3., 0.)['residual_j']), .02)

    def test_torque_work_sign_and_timestep(self):
        # Constant torque2Nm on I=1 for .5s, rest ->1rad/s.
        a = step_energy(0., 1., 2., .5, 1., 0., 0.)
        b = step_energy(1., 0., -2., .5, 1., 0., 0.)
        self.assertAlmostEqual(a['motor_work_j'], .5)
        self.assertAlmostEqual(b['motor_work_j'], -.5)
        self.assertAlmostEqual(a['residual_j'], 0.)
        self.assertAlmostEqual(b['residual_j'], 0.)
        self.assertGreater(abs(step_energy(0., 1., 2., .25, 1., 0., 0.)['residual_j']), .02)

    def test_wrong_torque_or_missing_loss_cannot_close(self):
        self.assertGreater(abs(step_energy(0., 1., -2., .5, 1., 0., 0.)['residual_j']), .02)
        self.assertGreater(abs(step_energy(2., 1., 0., .1, 1., 0., 0.)['residual_j']), .02)
        for args in [(0., 1., 2., 0., 1., 0., 0.),
                     (0., 1., 2., .1, -1., 0., 0.),
                     (0., 1., 2., .1, 1., -1., 0.),
                     (0., 1., 2., .1, 1., 0., -.1),
                     (0., math.nan, 2., .1, 1., 0., 0.)]:
            with self.assertRaises(ValueError):
                step_energy(*args)
