#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0
# Copyright (C) 2026 wentywenty

"""Select the motor models per bus in the product assembly record."""

import json
import os

from loader import assembly
from loader.plugin_helpers import plugin_params, result

PLUGIN = {
    'id': 'RP075',
    'station': ['robopi2', 'rdkx5', 'opi5pro', 'jetson', 'robopi5'],
    'clients': ['tui'],
    'author': 'wentywenty',
    'name': 'Assembly: motor models per bus',
    'version': '1.1',
    'lifecycle': 'testing',
    'kind': 'action',
    'generic': False,
    'safety': 'active',
    'category': 'motor',
    'component': ['motor'],
    'batch': False,
    'confirm': 'Write the motor bus/model list into /etc/roboparty/product.json?',
    'timeout_s': 10,
    'inputs': [
        {'name': 'buses', 'label': '总线列表（逗号分隔）', 'type': 'text',
         'default': 'can1,can2,can0,can3', 'required': False},
        {'name': 'models', 'label': '对应型号列表（逗号分隔）', 'type': 'text',
         'required': False},
    ],
    'documentation': {
        'title': '组装配置：电机型号',
        'criterion': '按总线写入 components.motor.buses/models；两组都留空写入 null（无电机）。型号为自由文本，数量与总线数一致。',
    },
}


def probe(buses, models):
    if os.geteuid() != 0:
        return result('fail', 'Root privileges required')
    bus_list = [item.strip() for item in str(buses or '').split(',') if item.strip()]
    model_list = [item.strip() for item in str(models or '').split(',') if item.strip()]
    if not bus_list and not model_list:
        try:
            data = assembly.update({'motor': None})
        except (OSError, ValueError) as exc:
            return result('error', str(exc))
        return result('pass', 'Motor configuration cleared (null)', details=assembly.summary(data))
    if not bus_list or len(bus_list) != len(model_list):
        return result('fail', 'bus and model lists must have the same non-empty length')
    try:
        data = assembly.update({'motor': {'buses': bus_list, 'models': model_list}})
    except (OSError, ValueError) as exc:
        return result('error', str(exc))
    return result('pass', f'{len(model_list)} motor model(s) recorded',
                  value=len(model_list), unit='buses', details=assembly.summary(data))


if __name__ == '__main__':
    print(json.dumps(probe(**plugin_params()), ensure_ascii=False))
