import unittest

from green_game import gamepad as gp


def state(forward=0., turn=0., careful=False, buttons=(), now=0.):
    pad = gp.PadState()
    pad.axes[gp.ABS_Y], pad.axes[gp.ABS_RX] = -forward, -turn
    pad.axes[gp.ABS_Z] = 1. if careful else 0.
    pad.buttons, pad.last_event_s = set(buttons), now
    return pad


class GamepadTest(unittest.TestCase):
    def test_axis_and_deadzone(self):
        self.assertEqual(gp.normalize_axis(0), -1.)
        self.assertEqual(gp.normalize_axis(255), 1.)
        self.assertEqual(gp.normalize_trigger(255), 1.)
        self.assertEqual(gp.apply_deadzone(.1), 0.)
        self.assertEqual(gp.apply_deadzone(-1.), -1.)

    def test_events_update_state(self):
        pad = gp.PadState()
        pad.apply(gp.EV_ABS, gp.ABS_Y, 0, 5.)
        pad.apply(gp.EV_KEY, 304, 1, 6.)
        self.assertEqual(pad.axes[gp.ABS_Y], -1.)
        self.assertEqual((pad.buttons, pad.last_event_s), ({'cross'}, 6.))
        pad.apply(gp.EV_KEY, 304, 0, 7.)
        self.assertEqual(pad.buttons, set())

    def test_commands_stay_in_the_verified_range(self):
        self.assertEqual(gp.stick_command(state(1.)), (gp.MAX_FORWARD_M_S, 0.))
        self.assertEqual(gp.stick_command(state(1., careful=True))[0], gp.CAREFUL_FORWARD_M_S)
        self.assertEqual(gp.stick_command(state(-1.))[0], 0.)
        speed, yaw = gp.stick_command(state(0., 1.))
        self.assertEqual((speed, yaw), (gp.MIN_TURN_SPEED_M_S, gp.MAX_YAW_RAD_S))

    def test_filter_limits_acceleration(self):
        command = gp.CommandFilter()
        row = command.update(state(1.), True, 0., .02)
        self.assertAlmostEqual(row['lin_vel_x'], gp.ACCELERATION_M_S2 * .02)

    def ramp(self, command, pad, connected, now):
        for step in range(200):
            row = command.update(pad, connected, now + step * .02, .02)
        return row

    def test_disconnect_silence_and_circle_stop_the_robot(self):
        silent = state(1.)
        silent.heartbeat_s = 0.
        for pad, connected, now in ((state(1.), False, 0.), (silent, True, 5.), (state(1.), True, 5.),
                                    (state(1., buttons=['circle']), True, 0.)):
            command = gp.CommandFilter()
            command.speed = .9
            self.assertEqual(self.ramp(command, pad, connected, now)['lin_vel_x'], 0.)

    def test_recent_stick_event_keeps_input_live_without_motion_node(self):
        command = gp.CommandFilter()
        row = command.update(state(1., now=4.99), True, 5., .02)
        self.assertGreater(row['lin_vel_x'], 0.)

    def test_stick_held_at_full_travel_keeps_walking(self):
        pad, command = state(1., now=0.), gp.CommandFilter()
        for step in range(300):
            pad.heartbeat_s = step * .02
            row = command.update(pad, True, step * .02, .02)
        self.assertAlmostEqual(row['lin_vel_x'], gp.MAX_FORWARD_M_S)

    def test_released_sticks_are_not_a_timeout(self):
        command = gp.CommandFilter()
        self.assertEqual(command.update(state(), True, 100., .02)['lin_vel_x'], 0.)

    def test_missing_device_is_reported(self):
        self.assertEqual(gp.find_gamepad(['/nonexistent/event0']), (None, None, None))


if __name__ == '__main__':
    unittest.main()
