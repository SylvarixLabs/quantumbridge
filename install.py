#!/usr/bin/env python3
"""Install or remove this user's QuantumBridge integration. No root required."""
import argparse
import datetime
import importlib.util
import math
from pathlib import Path
import shutil
import subprocess
import sys

HOME = Path.home()
ROOT = HOME / '.local/share/quantumbridge'
SERVICE = HOME / '.config/systemd/user/quantumbridge.service'
DESKTOP = HOME / '.local/share/applications/quantumbridge.desktop'
OSD = HOME / '.local/bin/quantum-osd.py'
UNIT = 'quantumbridge.service'
SOURCE = Path(__file__).resolve().parent


def run(*args, check=True):
    return subprocess.run(args, check=check, capture_output=True, text=True, timeout=15)


def install():
    for binary in ('pactl', 'pw-cli', 'pw-dump', 'systemctl', 'busctl'):
        if shutil.which(binary) is None:
            raise RuntimeError(f'Missing required program: {binary}')
    from PyQt6.QtWidgets import QApplication  # Verify the existing overlay dependency.
    files = {
        'quantumbridge.py': ROOT / 'quantumbridge.py',
        'quantumbridge-panel.py': ROOT / 'quantumbridge-panel.py',
        'quantum-osd.py': OSD,
        'quantumbridge.service': SERVICE,
        'quantumbridge.desktop': DESKTOP,
    }
    for name in files:
        if not (SOURCE / name).is_file():
            raise RuntimeError(f'Package is incomplete: {name}')
    backup = ROOT / 'backups' / ('install-' + datetime.datetime.now().strftime('%Y%m%d-%H%M%S'))
    backup.mkdir(parents=True)
    for name, target in files.items():
        if target.exists(): shutil.copy2(target, backup / name)
    # The running controller saves its state before stopping.
    run('systemctl', '--user', 'stop', UNIT, check=False)
    # Refuse to replace a manually running controller outside the user service.
    import fcntl, os
    runtime = Path(os.environ.get('XDG_RUNTIME_DIR', f'/run/user/{os.getuid()}'))
    with (runtime / 'quantumbridge.lock').open('w') as lock:
        try: fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError: raise RuntimeError('Stop the manually running QuantumBridge controller first')
        for name, target in files.items():
            target.parent.mkdir(parents=True, exist_ok=True)
            text = (SOURCE / name).read_text()
            if name == 'quantumbridge.desktop':
                # Desktop-entry Exec quoting, including spaces in a home path.
                script = str(ROOT / 'quantumbridge-panel.py').replace('\\', '\\\\').replace('"', '\\"').replace('`', '\\`').replace('$', '\\$').replace('%', '%%')
                text = text.replace('@PANEL_PATH@', '"' + script + '"')
            target.write_text(text)
    run('systemctl', '--user', 'daemon-reload')
    run('systemctl', '--user', 'enable', '--now', UNIT)
    print('Installed and enabled QuantumBridge. Open QuantumBridge from your application menu.')
    print('Previous files:', backup)


def uninstall(dry_run=False):
    targets = [SERVICE, DESKTOP, ROOT / 'quantumbridge.py', ROOT / 'quantumbridge-panel.py', OSD]
    if dry_run:
        print('Would stop and disable QuantumBridge, flatten its JBL balance gains into')
        print('ordinary desktop volumes, and remove these installed files:')
        for target in targets: print(target)
        print('Saved preferences, backups, and this package would be retained.')
        return
    run('systemctl', '--user', 'disable', '--now', UNIT, check=False)
    # An independent manually started controller must not race removal.
    import fcntl, os
    runtime = Path(os.environ.get('XDG_RUNTIME_DIR', f'/run/user/{os.getuid()}'))
    with (runtime / 'quantumbridge.lock').open('w') as lock:
        try: fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError: raise RuntimeError('Stop the manually running QuantumBridge controller first')
        controller = ROOT / 'quantumbridge.py'
        if controller.exists():
            spec = importlib.util.spec_from_file_location('quantumbridge_uninstall', controller)
            qb = importlib.util.module_from_spec(spec); spec.loader.exec_module(qb)
            audio = qb.Audio()
            try:
                qb.select_receiver()
                audio.resolve()
                snapshot = qb.pulse_snapshot()
            except (OSError, RuntimeError, subprocess.SubprocessError):
                print('JBL is absent; no live audio properties were changed.')
            else:
                # Preserve audible levels while removing independent attenuation.
                # Lower desktop levels before restoring unity gain to avoid a loud burst.
                for name in qb.SINKS:
                    node = audio.nodes[name]
                    props = next(p for p in node['info']['params']['Props'] if 'channelVolumes' in p)
                    gain = props['volume']
                    if not math.isfinite(gain) or not 0 <= gain <= 1:
                        raise RuntimeError('Unexpected gain; installed files retained for review')
                    values = [str(round(v['value'] * math.cbrt(gain))) for v in snapshot[name]['volume'].values()]
                    qb.command('pactl', 'set-sink-volume', name, *values)
                    audio.scalar(name, 1.0)
        for target in targets: target.unlink(missing_ok=True)
        run('systemctl', '--user', 'daemon-reload')
        run('systemctl', '--user', 'reset-failed', UNIT, check=False)
        print('QuantumBridge removed. Saved preferences and backups were retained.')

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--install', action='store_true')
    group.add_argument('--uninstall', action='store_true')
    parser.add_argument('--dry-run', action='store_true', help='Preview uninstall without changing anything')
    args = parser.parse_args()
    if args.dry_run and args.install: parser.error('--dry-run is supported for uninstall only')
    if args.install: install()
    else: uninstall(args.dry_run)


if __name__ == '__main__': main()
