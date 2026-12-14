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

from loader.plugin_helpers import plugin_params, result


PLUGIN = {
    'id': 'RP069',
    'station': ['robopi2', 'rdkx5', 'opi5pro', 'jetson', 'robopi5'],
    'clients': ['tui'],
    'author': 'wentywenty',
    'name': 'Bluetooth adapter, scan and pair',
    'version': '1.0',
    'lifecycle': 'testing',
    'kind': 'test',
    'generic': False,
    'safety': 'active',
    'category': 'network',
    'component': ['rpserver', 'bsp'],
    'requires': ['bluetooth'],
    'depends_on': [],
    'timeout_s': 60,
    'confirm': 'Scan or pair Bluetooth devices? Pairing changes the adapter state.',
    'inputs': [
        {'name': 'mode', 'label': '操作', 'type': 'choice',
         'choices': ['show', 'scan', 'pair'], 'default': 'show', 'required': True},
        {'name': 'address', 'label': '对端 MAC（pair 时必填）', 'type': 'text',
         'required': False, 'pattern': '[0-9A-Fa-f:]{17}'},
        {'name': 'seconds', 'label': '扫描秒数', 'type': 'integer',
         'default': 5, 'minimum': 1, 'maximum': 20},
    ],
    'documentation': {
        'title': '蓝牙适配器与扫描/配对',
        'criterion': 'show 要求控制器存在且 Powered=yes；scan 在指定秒数内列出对端；'
                     'pair 需要真实对端 MAC 并返回 Pairing successful。',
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


def show():
    process = run(['bluetoothctl', 'show'], 10)
    text = process.stdout or ''
    if process.returncode or 'Controller' not in text:
        return result('fail', 'no Bluetooth controller (bluetoothctl show)',
                      details={'stderr': (process.stderr or '').strip()[:300]})
    powered = re.search(r'Powered:\s*(yes|no)', text)
    controller = re.search(r'Controller\s+([0-9A-Fa-f:]{17})', text)
    details = {'controller': controller.group(1) if controller else None,
               'powered': bool(powered and powered.group(1) == 'yes'),
               'output': text.strip().splitlines()[:12]}
    if not (powered and powered.group(1) == 'yes'):
        return result('fail', 'Bluetooth controller is not powered', details=details)
    return result('pass', 'Bluetooth controller is powered', details=details)


def scan(seconds):
    process = run(['bluetoothctl', '--timeout', str(seconds), 'scan', 'on'], seconds + 15)
    text = (process.stdout or '') + (process.stderr or '')
    devices = {}
    for address, name in re.findall(r'Device\s+([0-9A-Fa-f:]{17})\s+(.*)', text):
        devices.setdefault(address.upper(), name.strip())
    details = {'seconds': seconds, 'devices': devices, 'count': len(devices)}
    if process.returncode and not devices:
        return result('fail', f'Bluetooth scan failed: {text.strip()[:200]}', details=details)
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
    if shutil.which('bluetoothctl') is None:
        return result('skip', 'bluetoothctl is not installed')
    if mode == 'show':
        return show()
    if mode == 'scan':
        return scan(seconds)
    if mode == 'pair':
        return pair(address)
    return result('fail', f'unsupported mode: {mode}')


if __name__ == '__main__':
    print(json.dumps(probe(**params()), ensure_ascii=False))
