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
import time
from pathlib import Path

from loader.plugin_helpers import plugin_params, result


PLUGIN = {
    'id': 'RP070',
    'station': ['robopi2', 'rdkx5', 'opi5pro', 'jetson', 'robopi5'],
    'clients': ['tui', 'csharp'],
    'author': 'wentywenty',
    'name': 'RTC time and drift',
    'version': '1.0',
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
         'default': 5, 'minimum': 0, 'maximum': 3600},
    ],
    'documentation': {
        'title': 'RTC 时间与偏差',
        'criterion': 'rtc0 存在且可读；RTC 与系统时间偏差在允许值内为 pass。'
                     '断电走时校验：记录本次时间，断电数分钟后复测，偏差应保持在同一量级。',
    },
}

RTC = Path('/sys/class/rtc/rtc0')


def params():
    if '--params' in sys.argv or '--params-stdin' in sys.argv:
        return plugin_params()
    return {}


def read(root, name):
    try:
        return (root / name).read_text(errors='replace').strip()
    except OSError:
        return ''


def hwclock():
    try:
        process = subprocess.run(['hwclock', '-r'], capture_output=True, text=True,
                                 timeout=5, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return f'unavailable: {exc}'
    if process.returncode:
        return f'failed: {(process.stderr or "").strip()[:200]}'
    return (process.stdout or '').strip()


def measure(max_drift=5, root=RTC):
    if not root.is_dir():
        return result('fail', 'no RTC device at /sys/class/rtc/rtc0')
    details = {
        'name': read(root, 'name'),
        'date': read(root, 'date'),
        'time': read(root, 'time'),
        'since_epoch': read(root, 'since_epoch'),
        'hctosys': read(root, 'hctosys'),
        'hwclock': hwclock(),
    }
    epoch = details['since_epoch']
    if not epoch.isdigit():
        return result('fail', 'RTC epoch is not readable', details=details)
    drift = int(epoch) - int(time.time())
    details.update({'drift_s': drift, 'max_drift_s': max_drift})
    if abs(drift) > max_drift:
        return result('needs_review',
                      f'RTC differs from system time by {drift}s (limit {max_drift}s)',
                      value=drift, unit='s', details=details)
    return result('pass', f'RTC readable, drift {drift}s', value=drift, unit='s',
                  details=details)


if __name__ == '__main__':
    print(json.dumps(measure(**params()), ensure_ascii=False))
