#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0
# Copyright (C) 2026 wentywenty

"""Select the arm/DOF layout in the product assembly record."""

import json
import os
from pathlib import Path

from loader import assembly
from loader.plugin_helpers import atomic_write, plugin_params, result

PLUGIN = {
    'id': 'RP076',
    'station': ['robopi2', 'rdkx5', 'opi5pro', 'jetson', 'robopi5'],
    'clients': ['tui'],
    'author': 'wentywenty',
    'name': 'Assembly: arm DOF layout',
    'version': '1.0',
    'lifecycle': 'testing',
    'kind': 'action',
    'generic': False,
    'safety': 'active',
    'category': 'motor',
    'component': ['motor', 'bsp'],
    'batch': False,
    'confirm': 'Write the arm DOF layout into /etc/roboparty/product.json?',
    'timeout_s': 10,
    'inputs': [
        {'name': 'arms', 'label': '每臂自由度（逗号分隔，如 7,7,5,5）', 'type': 'text',
         'default': '7,7,5,5', 'required': False},
    ],
    'documentation': {
        'title': '组装配置：自由度',
        'criterion': '把每臂自由度写入 components.dof.arms 并更新总 dof；留空写入 null（无机械臂）。每个值 1–12。',
    },
}


def probe(arms):
    if os.geteuid() != 0:
        return result('fail', 'Root privileges required')
    try:
        values = [int(item.strip()) for item in str(arms or '').split(',') if item.strip()]
    except ValueError:
        return result('fail', 'arms must be comma-separated integers')
    if not values:
        try:
            data = assembly.update({'dof': None})
            data['dof'] = 0
            atomic_write(Path(assembly.PRODUCT_FILE),
                         json.dumps(data, ensure_ascii=False, sort_keys=True) + '\n')
        except (OSError, ValueError) as exc:
            return result('error', str(exc))
        return result('pass', 'DOF layout cleared (null)', details=assembly.summary(data))
    if any(value < 1 or value > 12 for value in values):
        return result('fail', 'each arm DOF must be 1..12')
    try:
        data = assembly.update({'dof': {'arms': values, 'total': sum(values)}})
        data['dof'] = sum(values)
        atomic_write(Path(assembly.PRODUCT_FILE),
                     json.dumps(data, ensure_ascii=False, sort_keys=True) + '\n')
    except (OSError, ValueError) as exc:
        return result('error', str(exc))
    return result('pass', f'DOF layout {values} = {sum(values)}', value=sum(values),
                  unit='dof', details=assembly.summary(data))


if __name__ == '__main__':
    print(json.dumps(probe(**plugin_params()), ensure_ascii=False))
