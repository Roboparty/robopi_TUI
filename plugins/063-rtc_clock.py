#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0
# Copyright (C) 2026 wentywenty

"""Check hardware RTC presence, driver name, and power-loss time retention."""

import json

from loader.rtc_clock import probe


PLUGIN = {
    'id': 'RP063',
    'station': ['robopi2', 'rdkx5', 'opi5pro', 'jetson'],
    'clients': ['tui', 'csharp'],
    'author': 'MsFANRUI',
    'name': 'RTC clock and battery retention',
    'version': '1.2',
    'lifecycle': 'testing',
    'generic': True,
    'safety': 'passive',
    'category': 'system',
    'component': ['bsp'],
    'requires': ['rtc'],
    'timeout_s': 5,
    'documentation': {
        'title': 'RTC 实时时钟与掉电保持',
        'criterion': '当前 RTC 年份须 >= 2024，开机记录可用时也检查年份，防止联网校时掩盖回退。与系统时间偏差须在 300 秒内；无开机记录不能证明掉电保持。',
    },
}


if __name__ == '__main__':
    print(json.dumps(probe(), ensure_ascii=False))
