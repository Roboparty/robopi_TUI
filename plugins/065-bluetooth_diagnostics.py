#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0
# Copyright (C) 2026 wentywenty

"""Read-only Bluetooth controller, rfkill, and power state diagnostics."""

import json
from pathlib import Path
import re
import shutil
import subprocess

from loader.plugin_helpers import read_text, result


PLUGIN = {
    'id': 'RP065',
    'station': ['robopi2', 'rdkx5', 'opi5pro', 'jetson'],
    'clients': ['tui', 'csharp'],
    'author': 'MsFANRUI',
    'name': 'Bluetooth controller diagnostics',
    'version': '1.0',
    'lifecycle': 'testing',
    'generic': True,
    'safety': 'passive',
    'category': 'network',
    'component': ['rpserver', 'bsp'],
    'requires': [],
    'timeout_s': 10,
    'documentation': {
        'title': '蓝牙控制器只读诊断',
        'criterion': '检查 `/sys/class/bluetooth/hci*`、rfkill 开关与控制器上电状态。',
    },
}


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
            'up_running': extra.get('up', False),
        })
    details = {'controllers': controllers, 'rfkill': rfkill}
    if any(r['hard_blocked'] for r in rfkill):
        return result('fail', 'Bluetooth is hard-blocked by rfkill',
                      value=len(controllers), unit='controllers', details=details)
    if any(r['soft_blocked'] for r in rfkill):
        return result('needs_review', 'Bluetooth is soft-blocked by rfkill',
                      value=len(controllers), unit='controllers', details=details)
    up_count = sum(1 for c in controllers if c['up_running'])
    if up_count > 0:
        return result('pass',
                      f'{up_count}/{len(controllers)} Bluetooth controller(s) UP RUNNING',
                      value=up_count, unit='controllers', details=details)
    return result('needs_review',
                  f'{len(controllers)} Bluetooth controller(s) found but not UP RUNNING',
                  value=len(controllers), unit='controllers', details=details)


if __name__ == '__main__':
    print(json.dumps(probe(), ensure_ascii=False))
