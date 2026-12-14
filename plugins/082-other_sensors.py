#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0
# Copyright (C) 2026 wentywenty

"""Record additional sensors in the product assembly record."""

import json
import os

from loader import assembly
from loader.plugin_helpers import plugin_params, result

PLUGIN = {
    'id': 'RP082',
    'station': ['robopi2', 'rdkx5', 'opi5pro', 'jetson', 'robopi5'],
    'clients': ['tui'],
    'author': 'wentywenty',
    'name': 'Assembly: other sensors',
    'version': '1.0',
    'lifecycle': 'testing',
    'kind': 'action',
    'generic': False,
    'safety': 'active',
    'category': 'interfaces',
    'component': ['bsp'],
    'batch': False,
    'confirm': 'Write the extra sensor list into /etc/roboparty/product.json?',
    'timeout_s': 10,
    'inputs': [
        {'name': 'sensors', 'label': '传感器列表（type:model，逗号分隔；留空清除）',
         'type': 'text', 'required': False, 'default': ''},
    ],
    'documentation': {
        'title': '组装配置：其它传感器',
        'criterion': '把 type:model 列表写入 components.sensors；留空写入 null（未安装）。每项 type/model 非空。',
    },
}


def probe(sensors=''):
    if os.geteuid() != 0:
        return result('fail', 'Root privileges required')
    entries = []
    for item in str(sensors or '').split(','):
        item = item.strip()
        if not item:
            continue
        kind, separator, model = item.partition(':')
        if not separator or not kind.strip() or not model.strip():
            return result('fail', f'Invalid sensor entry: {item} (expected type:model)')
        entries.append({'type': kind.strip(), 'model': model.strip()})
    try:
        data = assembly.update({'sensors': entries if entries else None})
    except (OSError, ValueError) as exc:
        return result('error', str(exc))
    return result('pass', f'{len(entries)} extra sensor(s) recorded', value=len(entries),
                  unit='sensors', details=assembly.summary(data))


if __name__ == '__main__':
    print(json.dumps(probe(**plugin_params()), ensure_ascii=False))
