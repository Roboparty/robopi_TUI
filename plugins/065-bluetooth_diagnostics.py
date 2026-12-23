#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0
# Copyright (C) 2026 wentywenty

"""Read-only Bluetooth controller, rfkill, and power state diagnostics."""

import json

from loader.bluetooth import probe


PLUGIN = {
    'id': 'RP065',
    'station': ['robopi2', 'rdkx5', 'opi5pro', 'jetson'],
    'clients': ['tui', 'csharp'],
    'author': 'MsFANRUI',
    'name': 'Bluetooth controller diagnostics',
    'version': '1.1',
    'lifecycle': 'testing',
    'generic': True,
    'safety': 'query',
    'category': 'network',
    'component': ['rpserver', 'bsp'],
    'requires': [],
    'timeout_s': 15,
    'documentation': {
        'title': '蓝牙控制器只读诊断',
        'criterion': '检查 HCI、rfkill 和 bluetoothctl 上电状态，无法查询时参考 hciconfig。只读，不扫描或配对。',
    },
}


if __name__ == '__main__':
    print(json.dumps(probe(), ensure_ascii=False))
