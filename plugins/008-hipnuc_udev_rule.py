#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0
# Copyright (C) 2026 wentywenty

"""Verify roboparty-base installs the HiPNUC CAN udev rule."""

import json
from pathlib import Path
import subprocess

from loader import deb_assets
from loader.plugin_helpers import result


PLUGIN = {
    'id': 'RP008',
    'station': ['robopi2', 'rdkx5', 'opi5pro'],
    'clients': ['tui', 'csharp'],
    'author': 'wentywenty',
    'name': 'HiPNUC udev rule',
    'version': '1.1',
    'lifecycle': 'testing',
    'safety': 'passive',
    'category': 'interfaces',
    'component': ['imu', 'bsp'],
    'requires': [],
    'capabilities': ['hipnuc'],
    'timeout_s': 5,
    'documentation': {
        'title': 'HiPNUC udev 规则',
        'criterion': '`roboparty-base` 拥有并命名 `can_hipnuc` 规则；附带 `roboparty-imu` 版本与 `init_imu.sh` 是否存在。',
    },
}


RULE = Path('/etc/udev/rules.d/99-can_hipnuc.rules')


def probe(query=None, rule=RULE):
    if query is None:
        query = lambda: subprocess.run(
            ['dpkg-query', '-L', 'roboparty-base'],
            capture_output=True, text=True, timeout=2, check=False)
    try:
        completed = query()
        if completed.returncode:
            return result('fail', 'roboparty-base is not installed',
                          details={'diagnostic': completed.stderr.strip()[:200]})
        if str(rule) not in completed.stdout.splitlines() or not rule.is_file():
            return result('fail', 'HiPNUC udev rule is missing from roboparty-base')
        content = rule.read_text(encoding='utf-8')
        if 'NAME="can_hipnuc"' not in content:
            return result('fail', 'HiPNUC udev rule does not name can_hipnuc')
        return result('pass', 'roboparty-base provides the can_hipnuc rule',
                      details={'package': 'roboparty-base', 'rule': str(rule),
                               'imu_package': 'roboparty-imu',
                               'imu_version': deb_assets.version('roboparty-imu'),
                               'imu_tool': Path('/opt/roboparty/bin/init_imu.sh').is_file()})
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        return result('error', f'Could not inspect roboparty-base: {exc}')


if __name__ == '__main__':
    print(json.dumps(probe(), ensure_ascii=False))
