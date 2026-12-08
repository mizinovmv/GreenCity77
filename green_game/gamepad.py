"""PlayStation gamepad input through Linux evdev, mapped to bounded Green commands."""
import argparse
import fcntl
import glob
import math
import os
import select
import struct
import time
from dataclasses import dataclass, field

EVENT = struct.Struct('llHHi')
EV_KEY, EV_ABS = 1, 3
ABS_X, ABS_Y, ABS_Z, ABS_RX, ABS_RY, ABS_RZ = 0, 1, 2, 3, 4, 5
BUTTONS = {304: 'cross', 305: 'circle', 307: 'triangle', 308: 'square', 310: 'l1', 311: 'r1', 314: 'share', 315: 'options', 316: 'ps'}
SONY_VENDOR = 0x054c
MAX_FORWARD_M_S, CAREFUL_FORWARD_M_S = .9, .35
MAX_YAW_RAD_S, MIN_TURN_SPEED_M_S = .7, .3
ACCELERATION_M_S2, YAW_ACCELERATION_RAD_S2 = .8, 2.
DEADZONE, INPUT_TIMEOUT_S = .12, .5


def apply_deadzone(value, deadzone=DEADZONE):
    """Remove stick drift and keep the full output range."""
    magnitude = abs(value)
    if magnitude <= deadzone:
        return 0.
    return math.copysign(min(1., (magnitude - deadzone) / (1. - deadzone)), value)


def normalize_axis(value, low=0, high=255):
    return max(-1., min(1., 2. * (value - low) / (high - low) - 1.))


def normalize_trigger(value, low=0, high=255):
    return max(0., min(1., (value - low) / (high - low)))


@dataclass
class PadState:
    axes: dict = field(default_factory=lambda: {ABS_X: 0., ABS_Y: 0., ABS_RX: 0., ABS_RY: 0., ABS_Z: 0., ABS_RZ: 0.})
    buttons: set = field(default_factory=set)
    last_event_s: float | None = None
    heartbeat_s: float | None = None

    def apply(self, event_type, code, value, now):
        if event_type == EV_ABS and code in (ABS_X, ABS_Y, ABS_RX, ABS_RY):
            self.axes[code] = normalize_axis(value)
        elif event_type == EV_ABS and code in (ABS_Z, ABS_RZ):
            self.axes[code] = normalize_trigger(value)
        elif event_type == EV_KEY and code in BUTTONS:
            (self.buttons.add if value else self.buttons.discard)(BUTTONS[code])
        else:
            return
        self.last_event_s = now


def stick_command(state):
    """Forward walking and arcs only: these are the commands the frozen tracker handles directly."""
    forward = max(0., -apply_deadzone(state.axes[ABS_Y]))
    turn = -apply_deadzone(state.axes[ABS_RX])
    limit = CAREFUL_FORWARD_M_S if state.axes[ABS_Z] > .5 else MAX_FORWARD_M_S
    speed, yaw = forward * limit, turn * MAX_YAW_RAD_S
    if yaw and speed < MIN_TURN_SPEED_M_S:
        speed = min(limit, MIN_TURN_SPEED_M_S)
    return speed, yaw


class CommandFilter:
    """Rate-limit commands and stop on silence, an unplugged pad or the emergency button."""

    def __init__(self, max_forward=MAX_FORWARD_M_S):
        self.max_forward = max_forward
        self.speed, self.yaw = 0., 0.

    def update(self, state, connected, now, dt):
        # evdev reports only changes, so a stick held at full travel is silent. The motion stream proves the link.
        fresh_at = max((t for t in (state.last_event_s, state.heartbeat_s) if t is not None), default=-math.inf)
        stale = now - fresh_at > INPUT_TIMEOUT_S
        stopped = not connected or stale or 'circle' in state.buttons
        target_speed, target_yaw = (0., 0.) if stopped else stick_command(state)
        target_speed = min(target_speed, self.max_forward)
        self.speed += max(-ACCELERATION_M_S2 * dt, min(ACCELERATION_M_S2 * dt, target_speed - self.speed))
        self.yaw += max(-YAW_ACCELERATION_RAD_S2 * dt, min(YAW_ACCELERATION_RAD_S2 * dt, target_yaw - self.yaw))
        return {'lin_vel_x': self.speed, 'ang_vel_z': self.yaw}


def device_identity(path):
    """Return (vendor, name) through EVIOCGID and EVIOCGNAME."""
    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
    try:
        raw = bytearray(8)
        fcntl.ioctl(fd, 0x80084502, raw)
        name = bytearray(256)
        fcntl.ioctl(fd, 0x81004506, name)
        return struct.unpack('HHHH', raw)[1], bytes(name).split(b'\0')[0].decode(errors='replace')
    finally:
        os.close(fd)


def find_gamepad(paths=None):
    """Return the main Sony input node, its name and its motion sensor node when present."""
    main_path, main_name, motion_path = None, None, None
    for path in sorted(paths if paths is not None else glob.glob('/dev/input/event*')):
        try:
            vendor, name = device_identity(path)
        except OSError:
            continue
        if vendor != SONY_VENDOR:
            continue
        lowered = name.lower()
        if 'motion' in lowered:
            motion_path = motion_path or path
        elif 'touchpad' not in lowered and main_path is None:
            main_path, main_name = path, name
    return main_path, main_name, motion_path


class Gamepad:
    def __init__(self, path, motion_path=None):
        self.path, self.state, self.connected = path, PadState(), True
        self.fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
        self.motion_fd = os.open(motion_path, os.O_RDONLY | os.O_NONBLOCK) if motion_path else None

    def poll(self):
        if not self.connected:
            return self.state
        try:
            while select.select([self.fd], [], [], 0)[0]:
                data = os.read(self.fd, EVENT.size * 64)
                if not data:
                    raise OSError('gamepad closed')
                for offset in range(0, len(data) - EVENT.size + 1, EVENT.size):
                    _, _, event_type, code, value = EVENT.unpack_from(data, offset)
                    self.state.apply(event_type, code, value, time.monotonic())
            while self.motion_fd is not None and select.select([self.motion_fd], [], [], 0)[0]:
                if not os.read(self.motion_fd, EVENT.size * 64):
                    raise OSError('gamepad closed')
                self.state.heartbeat_s = time.monotonic()
        except OSError:
            self.connected = False
        return self.state

    def close(self):
        os.close(self.fd)
        if self.motion_fd is not None:
            os.close(self.motion_fd)


def main():
    parser = argparse.ArgumentParser(description='Show live gamepad commands without starting the simulator')
    parser.add_argument('--seconds', type=float, default=15.)
    args = parser.parse_args()
    path, name, motion = find_gamepad()
    if path is None:
        raise SystemExit('PlayStation gamepad not found')
    print(f'{name} at {path}, motion heartbeat: {motion}', flush=True)
    pad, command, end = Gamepad(path, motion), CommandFilter(), time.monotonic() + args.seconds
    while time.monotonic() < end:
        state = pad.poll()
        row = command.update(state, pad.connected, time.monotonic(), .05)
        print(f"v={row['lin_vel_x']:.2f} m/s yaw={row['ang_vel_z']:.2f} rad/s buttons={sorted(state.buttons)} connected={pad.connected}", flush=True)
        time.sleep(.05)
    pad.close()


if __name__ == '__main__':
    main()
