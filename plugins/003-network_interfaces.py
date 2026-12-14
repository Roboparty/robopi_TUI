#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0
# Copyright (C) 2026 wentywenty

"""Snapshot network interfaces without sending packets."""

import json
from pathlib import Path
import re
import subprocess

from loader.plugin_helpers import read_text, result


PLUGIN = {
    'id': 'RP003',
    'station': ['robopi2', 'rdkx5', 'opi5pro', 'jetson', 'robopi5'],
    'clients': ['tui', 'csharp'],
    'author': 'wentywenty',
    'name': 'Network interface inventory',
    'version': '1.1',
    'lifecycle': 'testing',
    'generic': True,
    'safety': 'passive',
    'category': 'network',
    'component': ['rpserver'],
    'requires': ['network'],
    'timeout_s': 5,
    'documentation': {
        'title': '网络接口清单',
        'criterion': '记录非 loopback 接口的状态、驱动、链路速率与 IPv4 地址，结果待人工复核。',
    },
}


NET_ROOT = Path('/sys/class/net')


def _ipv4_map():
    try:
        completed = subprocess.run(['ip', '-4', '-o', 'addr', 'show'],
                                   capture_output=True, text=True, timeout=3, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return {}
    if completed.returncode != 0:
        return {}
    addrs = {}
    for line in completed.stdout.splitlines():
        match = re.match(r'^\d+:\s+([^\s:]+)\s+inet\s+(\S+)', line.strip())
        if match:
            addrs.setdefault(match.group(1), []).append(match.group(2))
    return addrs


def _driver_name(path):
    driver = path / 'device' / 'driver'
    try:
        return driver.resolve().name if driver.exists() else ''
    except OSError:
        return ''


def probe(root=NET_ROOT):
    ipv4 = _ipv4_map() if Path(root) == NET_ROOT else {}
    interfaces = []
    for path in sorted(root.iterdir()) if root.is_dir() else []:
        if path.name == 'lo':
            continue
        carrier = read_text(path / 'carrier')
        speed = read_text(path / 'speed') if carrier == '1' else ''
        if speed.startswith('-'):
            speed = ''
        interfaces.append({
            'name': path.name,
            'operstate': read_text(path / 'operstate'),
            'carrier': carrier,
            'speed': f'{speed}Mb/s' if speed else '',
            'driver': _driver_name(path),
            'ipv4': ', '.join(ipv4.get(path.name, [])),
            'address': read_text(path / 'address'),
        })
    if not interfaces:
        return result('skip', 'No non-loopback network interfaces found')
    return result('needs_review', f'{len(interfaces)} network interface(s) observed',
                  value=len(interfaces), unit='interfaces', details={'interfaces': interfaces})


if __name__ == '__main__':
    print(json.dumps(probe(), ensure_ascii=False))
