#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0
# Copyright (C) 2026 wentywenty

"""Read the RTC and compare it with the system clock (read-only).

Retention after a power cycle is a manual step: note the value reported here,
remove power for a few minutes, then run this test again.
"""

import json
import subprocess
import sys
from pathlib import Path

from loader.plugin_helpers import plugin_params, read_text
from loader.rtc_clock import MAX_DRIFT_S, probe


PLUGIN = {
    'id': 'RP070',
    'station': ['robopi2', 'rdkx5', 'opi5pro', 'jetson', 'robopi5'],
    'clients': ['tui', 'csharp'],
    'author': 'wentywenty',
    'name': 'RTC adjustable drift and hwclock (manual)',
    'version': '1.1',
    'batch': False,
    'lifecycle': 'testing',
    'kind': 'test',
    'generic': False,
    'safety': 'query',
    'category': 'system',
    'component': ['bsp'],
    'requires': ['rtc'],
    'depends_on': [],
    'timeout_s': 10,
    'inputs': [
        {'name': 'max_drift', 'label': '允许偏差（秒）', 'type': 'integer',
         'default': 300, 'minimum': 0, 'maximum': 3600},
    ],
    'documentation': {
        'title': 'RTC 自定义偏差与 hwclock（单项复测）',
        'criterion': '复用 RP063 的当前与开机年份检查，允许自定义偏差（默认 300 秒），附 hwclock 读数。'
                     '断电走时校验：记录本次时间，断电数分钟后复测，偏差应保持在同一量级。',
    },
}

RTC = Path('/sys/class/rtc/rtc0')


def params():
    if '--params' in sys.argv or '--params-stdin' in sys.argv:
        return plugin_params()
    return {}


def hwclock():
    try:
        process = subprocess.run(['hwclock', '-r'], capture_output=True, text=True,
                                 timeout=5, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return f'unavailable: {exc}'
    if process.returncode:
        return f'failed: {(process.stderr or "").strip()[:200]}'
    return (process.stdout or '').strip()


def measure(max_drift=MAX_DRIFT_S, root=RTC):
    report = probe(root=root.parent, max_drift=max_drift)
    if report['status'] != 'skip':
        report['details'].update(hctosys=read_text(root / 'hctosys'), hwclock=hwclock())
    return report


if __name__ == '__main__':
    print(json.dumps(measure(**params()), ensure_ascii=False))
