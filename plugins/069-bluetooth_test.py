#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0
# Copyright (C) 2026 wentywenty

"""Inspect the Bluetooth adapter, scan for peers and optionally pair.

``show``/``scan`` are diagnostic; ``pair`` changes adapter state and needs a
peer device. Read the MAC from ``bluetoothctl devices`` first.
"""

import json
import re
import shutil
import subprocess
import sys

from loader.bluetooth import probe as show
from loader.plugin_helpers import plugin_params, result


PLUGIN = {
    'id': 'RP069',
    'station': ['robopi2', 'rdkx5', 'opi5pro', 'jetson', 'robopi5'],
    'clients': ['tui'],
    'author': 'wentywenty',
    'name': 'Bluetooth scan, pair and connect',
    'version': '1.1',
    'lifecycle': 'testing',
    'kind': 'test',
    'generic': False,
    'safety': 'active',
    'category': 'network',
    'component': ['rpserver', 'bsp'],
    'requires': ['bluetooth'],
    'depends_on': [],
    'timeout_s': 60,
    'confirm': 'Run Bluetooth test? Pair mode pairs and connects to the peer.',
    'inputs': [
        {'name': 'mode', 'label': '操作', 'type': 'choice',
         'choices': ['show', 'scan', 'pair'], 'default': 'show', 'required': True},
        {'name': 'address', 'label': '对端 MAC（pair 时必填）', 'type': 'text',
         'required': False, 'pattern': '[0-9A-Fa-f:]{17}'},
        {'name': 'seconds', 'label': '扫描秒数', 'type': 'integer',
         'default': 5, 'minimum': 1, 'maximum': 20},
    ],
    'documentation': {
        'title': '蓝牙扫描、配对与连接',
        'criterion': 'show 复用 RP065；scan 成功且发现设备才通过，未发现设备需复核；'
                     'pair 需要真实对端 MAC，须配对并连接成功。',
    },
}

MAC = re.compile(r'[0-9A-Fa-f]{2}(?::[0-9A-Fa-f]{2}){5}\Z')


def params():
    if '--params' in sys.argv or '--params-stdin' in sys.argv:
        return plugin_params()
    return {}


def run(command, timeout):
    return subprocess.run(command, capture_output=True, text=True, timeout=timeout,
                          check=False)


def scan(seconds):
    process = run(['bluetoothctl', '--timeout', str(seconds), 'scan', 'on'], seconds + 15)
    text = (process.stdout or '') + (process.stderr or '')
    devices = {}
    for address, name in re.findall(r'Device\s+([0-9A-Fa-f:]{17})\s+(.*)', text):
        devices.setdefault(address.upper(), name.strip())
    details = {'seconds': seconds, 'devices': devices, 'count': len(devices)}
    if process.returncode:
        return result('fail', f'Bluetooth scan failed: {text.strip()[:200]}', details=details)
    if not devices:
        return result('needs_review', 'No devices found; make a nearby peer discoverable and retry',
                      value=0, unit='devices', details=details)
    return result('pass', f'scanned {seconds}s, {len(devices)} device(s)', value=len(devices),
                  unit='devices', details=details)


def pair(address):
    if not MAC.fullmatch(address or ''):
        return result('fail', 'invalid peer MAC address')
    address = address.upper()
    paired = run(['bluetoothctl', 'pair', address], 25)
    paired_text = (paired.stdout or '') + (paired.stderr or '')
    details = {'address': address, 'pair': paired_text.strip().splitlines()[-8:]}
    if paired.returncode or 'Pairing successful' not in paired_text:
        return result('fail', f'pairing {address} failed', details=details)
    connected = run(['bluetoothctl', 'connect', address], 25)
    connected_text = (connected.stdout or '') + (connected.stderr or '')
    details['connect'] = connected_text.strip().splitlines()[-8:]
    ok = connected.returncode == 0 and 'Connection successful' in connected_text
    return result('pass' if ok else 'fail',
                  f'paired and connected {address}' if ok else f'paired but connect {address} failed',
                  details=details)


def probe(mode='show', address='', seconds=5):
    if mode == 'show':
        return show()
    if shutil.which('bluetoothctl') is None:
        return result('skip', 'bluetoothctl is not installed')
    if mode == 'scan':
        return scan(seconds)
    if mode == 'pair':
        return pair(address)
    return result('fail', f'unsupported mode: {mode}')


if __name__ == '__main__':
    print(json.dumps(probe(**params()), ensure_ascii=False))
