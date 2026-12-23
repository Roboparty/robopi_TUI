# SPDX-License-Identifier: GPL-3.0
# Copyright (C) 2026 wentywenty

"""Read-only controller checks shared by RP065 and RP069 show."""

from pathlib import Path
import re
import shutil
import subprocess

from loader.plugin_helpers import read_text, result


BT_ROOT = Path('/sys/class/bluetooth')
RFKILL_ROOT = Path('/sys/class/rfkill')


def _rfkill_bt(root=RFKILL_ROOT):
    entries = []
    for path in sorted(Path(root).glob('rfkill*')) if Path(root).is_dir() else []:
        if read_text(path / 'type') != 'bluetooth':
            continue
        entries.append({
            'name': read_text(path / 'name'),
            'soft_blocked': read_text(path / 'soft') == '1',
            'hard_blocked': read_text(path / 'hard') == '1',
        })
    return entries


def _hciconfig_info():
    if not shutil.which('hciconfig'):
        return {}
    try:
        completed = subprocess.run(['hciconfig', '-a'], capture_output=True, text=True,
                                   timeout=5, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return {}
    if completed.returncode != 0:
        return {}
    info = {}
    current = None
    for line in completed.stdout.splitlines():
        head = re.match(r'^(hci\d+):\s*(.*)', line)
        if head:
            current = head.group(1)
            info[current] = {'up': False, 'address': '', 'bus': ''}
            bus = re.search(r'Bus:\s*(\S+)', head.group(2))
            if bus:
                info[current]['bus'] = bus.group(1)
        elif current:
            addr = re.search(r'BD Address:\s*([0-9A-Fa-f:]{17})', line)
            if addr:
                info[current]['address'] = addr.group(1)
            if 'UP RUNNING' in line:
                info[current]['up'] = True
    return info


def _power_state():
    if not shutil.which('bluetoothctl'):
        return None
    try:
        process = subprocess.run(['bluetoothctl', 'show'], capture_output=True,
                                 text=True, timeout=5, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None
    text = process.stdout or ''
    controller = re.search(r'Controller\s+([0-9A-Fa-f:]{17})', text)
    powered = re.search(r'^\s*Powered:\s*(yes|no)\s*$', text, re.M)
    if process.returncode or not controller or not powered:
        return None
    return {'controller': controller.group(1), 'powered': powered.group(1) == 'yes'}


def probe(bt_root=BT_ROOT, rfkill_root=RFKILL_ROOT):
    rfkill = _rfkill_bt(rfkill_root)
    hci_paths = sorted(Path(bt_root).glob('hci*')) if Path(bt_root).is_dir() else []
    if not hci_paths:
        return result('skip', 'No Bluetooth HCI controller found',
                      details={'rfkill': rfkill})
    hci_info = _hciconfig_info() if Path(bt_root) == BT_ROOT else {}
    controllers = []
    for path in hci_paths:
        name = path.name
        extra = hci_info.get(name, {})
        controllers.append({
            'name': name,
            'bus': extra.get('bus', ''),
            'address': extra.get('address', ''),
            'up_running': extra.get('up'),
        })
    details = {'controllers': controllers, 'rfkill': rfkill}
    if any(r['hard_blocked'] for r in rfkill):
        return result('fail', 'Bluetooth is hard-blocked by rfkill',
                      value=len(controllers), unit='controllers', details=details)
    if any(r['soft_blocked'] for r in rfkill):
        return result('needs_review', 'Bluetooth is soft-blocked by rfkill',
                      value=len(controllers), unit='controllers', details=details)
    state = _power_state() if Path(bt_root) == BT_ROOT else None
    if state:
        details.update(state)
        if not state['powered']:
            return result('fail', 'Bluetooth controller is not powered', details=details)
        return result('pass', 'Bluetooth controller is powered', details=details)
    up_count = sum(1 for c in controllers if c['up_running'])
    if up_count > 0:
        return result('pass',
                      f'{up_count}/{len(controllers)} Bluetooth controller(s) UP RUNNING',
                      value=up_count, unit='controllers', details=details)
    return result('needs_review',
                  f'{len(controllers)} Bluetooth controller(s) found; power not confirmed',
                  value=len(controllers), unit='controllers', details=details)
