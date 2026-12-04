#!/usr/bin/env python3
"""QuantumBridge: native master volume plus independent PipeWire balance gain."""
import fcntl
import json
import logging
import math
import os
from pathlib import Path
import selectors
import signal
import subprocess
import sys
import time

HID_PREFIX = 'usb-Harman_International_Inc_JBL_Quantum_950_Wireless_'
HID_SUFFIX = '-if05-hidraw'
SINKS = ()


def discover_receiver(directory=Path('/dev/input/by-id')):
    matches = sorted(directory.glob(f'{HID_PREFIX}*{HID_SUFFIX}'))
    if len(matches) != 1:
        raise RuntimeError('Connect exactly one JBL Quantum 950 Wireless USB receiver')
    serial = matches[0].name.removeprefix(HID_PREFIX).removesuffix(HID_SUFFIX)
    if not serial:
        raise RuntimeError('The JBL receiver has no serial in its device name')
    prefix = f'alsa_output.{HID_PREFIX}{serial}-00'
    return matches[0], (prefix + '.pro-output-0', prefix + '.pro-output-1')


def select_receiver():
    global SINKS
    path, SINKS = discover_receiver()
    return path


VOLUME_STEP = 2
BALANCE_STEP = 5
BALANCE_DIRECTION = 1
DISC_HEADER = bytes.fromhex('86 00 dd 03 00 01 00 08 00 00 00 a0 0f 02 00')
LOG = logging.getLogger('quantumbridge')
VERSION = '1.0.2'
FALLBACK_SYNC_INTERVAL = 5.0
RUNTIME = Path(os.environ.get('XDG_RUNTIME_DIR', f'/run/user/{os.getuid()}'))
STATE_DIR = Path(os.environ.get('XDG_STATE_HOME', str(Path.home() / '.local/state'))) / 'quantumbridge'
STATUS_FILE = RUNTIME / 'quantumbridge-status.json'


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + '.tmp')
    with temporary.open('w') as stream:
        os.chmod(temporary, 0o600)
        json.dump(value, stream, allow_nan=False)
        stream.write('\n')
    temporary.replace(path)


def publish(status, detail='', audio=None):
    value = {'version': VERSION, 'pid': os.getpid(), 'status': status, 'detail': detail}
    if audio is not None:
        value.update(master=audio.master, balance=audio.balance)
    write_json(STATUS_FILE, value)


class State:
    def __init__(self, path=None):
        self.path = path or STATE_DIR / 'state.json'
        self.balance = None
        self.master = None
        self.dirty = False
        self.last_write = time.monotonic()
        try:
            data = json.loads(self.path.read_text())
            balance, master = data['balance'], data['master']
            if (type(balance) not in (int, float) or type(master) not in (int, float)
                    or not math.isfinite(balance) or not math.isfinite(master)
                    or not -100 <= balance <= 100 or not 0 <= master <= 100):
                raise ValueError('Invalid saved audio levels')
            self.balance, self.master = balance, master
        except FileNotFoundError:
            pass
        except (OSError, ValueError, KeyError, TypeError):
            LOG.warning('Saved state could not be read; adopting current audio levels')

    def update(self, audio):
        if (self.balance, self.master) != (audio.balance, audio.master):
            self.balance, self.master = audio.balance, audio.master
            self.dirty = True
        publish('connected', 'JBL Quantum 950 is ready', audio)

    def flush(self, force=False):
        if self.dirty and (force or time.monotonic() - self.last_write >= 1):
            write_json(self.path, {'version': 1, 'balance': self.balance, 'master': self.master})
            self.dirty = False
            self.last_write = time.monotonic()


def clamp(value, minimum, maximum):
    return max(minimum, min(maximum, value))


def command(*args):
    return subprocess.run(args, check=True, capture_output=True,
                          text=True, timeout=3).stdout


def pulse_snapshot():
    return {s['name']: s for s in json.loads(command('pactl', '-f', 'json', 'list', 'sinks'))}


def levels(sink):
    return tuple(v['value'] / 65536 for v in sink['volume'].values())


def balance_gains(balance):
    # Pulse percentages are cube roots of PipeWire linear amplitude.
    return ((1 - max(0, balance) / 100) ** 3,
            (1 - max(0, -balance) / 100) ** 3)


class Audio:
    def __init__(self, state=None):
        self.state = state
        self.nodes = {}
        self.last = {}
        self.master = 0.0
        self.balance = 0.0
        self.ready = False

    def resolve(self):
        found = {}
        for node in json.loads(command('pw-dump')):
            props = node.get('info', {}).get('props', {})
            if props.get('node.name') in SINKS and props.get('media.class') == 'Audio/Sink':
                found[props['node.name']] = node
        if set(found) != set(SINKS):
            raise RuntimeError('Both JBL Pro Audio outputs must be connected')
        if self.nodes:
            for name in SINKS:
                if found[name]['info']['props']['object.serial'] != self.nodes[name]['info']['props']['object.serial']:
                    raise RuntimeError('JBL audio nodes were replaced; reconnecting')
        self.nodes = found
        return found

    def scalar(self, name, value):
        node = self.nodes[name]
        command('pw-cli', 'set-param', str(node['id']), 'Props',
                json.dumps({'volume': value}))

    def initialise(self):
        self.resolve()
        snapshot = pulse_snapshot()
        effective = []
        for name in SINKS:
            lv = levels(snapshot[name])
            if len(lv) != 2 or abs(lv[0] - lv[1]) > 2 / 65536:
                raise RuntimeError('Unequal stereo channel levels: refusing to replace existing channel balance')
            props = next(p for p in self.nodes[name]['info']['params']['Props'] if 'channelVolumes' in p)
            scalar = props['volume']
            if not 0 <= scalar <= 1 or props.get('softMute') or props.get('softVolumes') != [1.0, 1.0]:
                raise RuntimeError('Unexpected existing software gain; refusing to overwrite it')
            effective.append(lv[0] * math.cbrt(scalar))
        self.master = max(effective) * 100
        if self.master > 100.01:
            raise RuntimeError('Existing JBL volume exceeds 100%; lower it before starting')
        if max(effective) > 0:
            self.balance = (100 * (1 - effective[0] / effective[1])
                            if effective[1] >= effective[0]
                            else -100 * (1 - effective[1] / effective[0]))
        if self.state is not None and self.state.balance is not None:
            # Current desktop volume wins over historical volume. Balance is independent.
            self.master = clamp(max(max(levels(snapshot[n])) for n in SINKS) * 100, 0, 100)
            self.balance = self.state.balance
        self.ready = True
        # Set attenuation first: migrating to a shared master cannot cause a loud burst.
        original_scalars = {name: next(p for p in node['info']['params']['Props']
                            if 'channelVolumes' in p)['volume']
                            for name, node in self.nodes.items()}
        try:
            self.apply_balance()
            self.apply_master()
        except Exception:
            # A failed initialisation must not leave half of the migration applied.
            try:
                self.resolve()
                for name in SINKS:
                    command('pactl', 'set-sink-volume', name,
                            *[str(v['value']) for v in snapshot[name]['volume'].values()])
                    self.scalar(name, original_scalars[name])
            except Exception:
                LOG.exception('Could not restore initial audio snapshot')
            raise
        self.log_state('Initialised from current audible levels')

    def apply_balance(self):
        self.resolve()
        previous = {name: next(p for p in node['info']['params']['Props']
                    if 'channelVolumes' in p)['volume']
                    for name, node in self.nodes.items()}
        touched = []
        try:
            for name, value in zip(SINKS, balance_gains(self.balance)):
                touched.append(name)
                self.scalar(name, value)
        except Exception:
            try:
                self.resolve()
                for name in touched:
                    self.scalar(name, previous[name])
            except Exception:
                LOG.exception('Could not restore previous balance gain')
            raise

    def apply_master(self):
        snapshot = pulse_snapshot()
        default = command('pactl', 'get-default-sink').strip()
        ordered = sorted(SINKS, key=lambda n: n != default)
        target = self.master / 100
        for name in ordered:
            if any(abs(v - target) > 2 / 65536 for v in levels(snapshot[name])):
                command('pactl', 'set-sink-volume', name, f'{self.master:.6f}%')
        after = pulse_snapshot()
        self.last = {name: levels(after[name]) for name in SINKS}

    def sync(self):
        self.resolve()
        snapshot = pulse_snapshot()
        if any(name not in snapshot for name in SINKS):
            raise RuntimeError('JBL disconnected')
        changed = [n for n in SINKS if any(abs(a-b) > 2/65536
                   for a,b in zip(levels(snapshot[n]), self.last[n]))]
        if changed:
            default = command('pactl', 'get-default-sink').strip()
            source = default if default in changed else changed[-1]
            self.master = clamp(max(levels(snapshot[source])) * 100, 0, 100)
            self.apply_master()
            self.log_state('External master change')

    def rotate_master(self, direction):
        self.sync()
        self.master = clamp(self.master + direction * VOLUME_STEP, 0, 100)
        self.apply_master()
        self.log_state('Disc volume')

    def rotate_balance(self, direction):
        self.sync()
        self.balance = clamp(self.balance + direction * BALANCE_STEP * BALANCE_DIRECTION, -100, 100)
        if abs(self.balance) < BALANCE_STEP / 2:
            self.balance = 0.0
        self.apply_balance()
        self.log_state('Disc balance')

    def log_state(self, reason):
        LOG.info('%s: master %.2f%%; balance %+.2f', reason, self.master, self.balance)
        if self.state is not None:
            self.state.update(self)


def overlay_environment():
    # Plasma can export its display addresses after this service has started.
    # Read the user manager's current values when a graphical child is needed.
    environment = os.environ.copy()
    display_keys = {'WAYLAND_DISPLAY', 'DISPLAY', 'XAUTHORITY', 'XDG_SESSION_TYPE'}
    try:
        reply = command(
            'busctl', '--user', '--json=short', 'get-property',
            'org.freedesktop.systemd1', '/org/freedesktop/systemd1',
            'org.freedesktop.systemd1.Manager', 'Environment',
        )
        for entry in json.loads(reply)['data']:
            key, _, value = entry.partition('=')
            if key in display_keys and value:
                environment[key] = value
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        LOG.debug('Could not refresh the graphical session environment: %s', error)

    if environment.get('XDG_SESSION_TYPE') == 'wayland' or environment.get('WAYLAND_DISPLAY'):
        display = environment.get('WAYLAND_DISPLAY')
        if not display or not (RUNTIME / display).is_socket():
            raise RuntimeError('Plasma Wayland display is not ready')
        environment['QT_QPA_PLATFORM'] = 'wayland'
    elif not environment.get('DISPLAY'):
        raise RuntimeError('Graphical display is not ready')
    return environment


class Overlay:
    def __init__(self):
        self.process = None
        self.next_launch = 0.0

    def show(self, balance, master):
        if self.process is None or self.process.poll() is not None:
            now = time.monotonic()
            if now < self.next_launch:
                return
            self.next_launch = now + 1
            try:
                self.process = subprocess.Popen(
                    [sys.executable, str(Path.home() / '.local/bin/quantum-osd.py'), '--serve'],
                    env=overlay_environment(), stdin=subprocess.PIPE, text=True,
                )
            except (OSError, RuntimeError) as error:
                LOG.warning('Balance overlay unavailable: %s', error)
                return
        try:
            self.process.stdin.write(json.dumps({'game': round((100-balance)/2),
                                                 'master': round(master)}) + '\n')
            self.process.stdin.flush()
        except (BrokenPipeError, OSError):
            LOG.exception('Balance overlay unavailable')
            self.close()

    def close(self):
        if self.process is not None:
            if self.process.poll() is None:
                self.process.stdin.close()
                try:
                    self.process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    self.process.terminate()
                    self.process.wait(timeout=3)
            self.process = None


class Controller:
    def __init__(self, audio, overlay):
        self.audio = audio
        self.overlay = overlay
        self.disc_pressed = False

    def handle_report(self, data):
        # Preserve the verified HID report format and direction mapping.
        if len(data) != 64 or not data.startswith(DISC_HEADER):
            return
        action, value = data[15], data[16]
        if action == 0x01:
            self.disc_pressed = True
        elif action == 0x02:
            self.disc_pressed = False
        elif action == 0x03:
            if value == 0x01:
                direction = 1
            elif value == 0xff:
                direction = -1
            else:
                return
            if self.disc_pressed:
                self.audio.rotate_balance(direction)
                self.overlay.show(self.audio.balance, self.audio.master)
            else:
                self.audio.rotate_master(direction)


# The receiver returns to ordinary consumer volume keys after USB reconnection.
# QuantumENGINE sends this host-presence poll once per second. The same packet
# is documented in MyJBxHeadsetControl/src/jbl-path.ts (MIT), commit
# 312b57b7bf13c15725b21e3e344553499f97cea8. On this receiver it restores the
# verified 0x86 disc events; it does not change EQ, ANC, firmware, or audio routing.
HOST_POLL = bytes.fromhex('88 00 dd 04 00 01 00 02 00 43') + bytes(54)


def poll_receiver(fd):
    # Linux HIDIOCSFEATURE(64): _IOWR('H', 0x06, char[64]). Works with the
    # existing read-only HID handle and permissions; no broader device access.
    packet = bytearray(HOST_POLL)
    result = fcntl.ioctl(fd, 0xC0404806, packet, True)
    if result != len(packet):
        raise RuntimeError('JBL host-presence poll was not accepted')


def connected_session(state):
    overlay = Overlay()
    subscriber = None
    fd = None
    try:
        fd = os.open(select_receiver(), os.O_RDONLY | os.O_NONBLOCK)
        poll_receiver(fd)
        next_poll = time.monotonic() + 1
        audio = Audio(state)
        audio.initialise()
        controller = Controller(audio, overlay)
        subscriber = subprocess.Popen(['pactl', 'subscribe'], stdout=subprocess.PIPE,
                                      stderr=subprocess.DEVNULL)
        os.set_blocking(subscriber.stdout.fileno(), False)
        with selectors.DefaultSelector() as selector:
            selector.register(fd, selectors.EVENT_READ, 'hid')
            selector.register(subscriber.stdout, selectors.EVENT_READ, 'pulse')
            last_sync = time.monotonic()
            pulse_buffer = b''
            LOG.info('Connected; HID controls active. No default output changes.')
            while True:
                for key, _ in selector.select(timeout=0.25):
                    if key.data == 'hid':
                        try:
                            data = os.read(fd, 4096)
                        except BlockingIOError:
                            continue
                        if not data:
                            raise RuntimeError('JBL HID disconnected')
                        controller.handle_report(data)
                    else:
                        try:
                            data = os.read(subscriber.stdout.fileno(), 65536)
                        except BlockingIOError:
                            continue
                        if not data:
                            raise RuntimeError('Audio event subscription ended')
                        # Our own diagnostic clients produce client-added/removed
                        # events. Reacting to those creates a self-sustaining loop.
                        pulse_buffer += data
                        events = pulse_buffer.split(b'\n')
                        pulse_buffer = events.pop()
                        if any(b' on sink #' in event for event in events):
                            audio.sync()
                            last_sync = time.monotonic()
                if time.monotonic() - last_sync >= FALLBACK_SYNC_INTERVAL:
                    audio.sync()
                    last_sync = time.monotonic()
                if time.monotonic() >= next_poll:
                    poll_receiver(fd)
                    next_poll = time.monotonic() + 1
                state.flush()
    finally:
        if fd is not None:
            os.close(fd)
        if subscriber is not None:
            if subscriber.poll() is None:
                subscriber.terminate()
            try:
                subscriber.wait(timeout=3)
            except subprocess.TimeoutExpired:
                subscriber.kill()
                subscriber.wait(timeout=3)
        overlay.close()
        state.flush(force=True)


def run_daemon(state, session=connected_session, pause=time.sleep):
    last_error = None
    while True:
        try:
            session(state)
        except (OSError, RuntimeError, KeyError, ValueError, StopIteration,
                subprocess.SubprocessError) as error:
            detail = str(error)
            publish('waiting', detail)
            if detail != last_error:
                LOG.warning('Waiting for headset/audio: %s', detail)
                last_error = detail
            pause(2)


def main():
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')
    def stop(signum, frame):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, stop)
    state = None
    with (RUNTIME / 'quantumbridge.lock').open('w') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            LOG.error('QuantumBridge is already running')
            return 1
        try:
            state = State()
            publish('starting', 'Connecting to the headset')
            LOG.info('QuantumBridge %s starting', VERSION)
            run_daemon(state)
        except KeyboardInterrupt:
            LOG.info('Stopped; existing audio levels and balance retained')
        finally:
            if state is not None:
                state.flush(force=True)
            publish('stopped', 'QuantumBridge is stopped')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
