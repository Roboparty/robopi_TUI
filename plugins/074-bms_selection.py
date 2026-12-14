#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0
# Copyright (C) 2026 wentywenty

"""Select the BMS model in the product assembly record."""

import json
import os

from loader import assembly
from loader.plugin_helpers import plugin_params, result

PLUGIN = {
    'id': 'RP074',
    'station': ['robopi2', 'rdkx5', 'opi5pro', 'jetson', 'robopi5'],
    'clients': ['tui'],
    'author': 'wentywenty',
    'name': 'Assembly: BMS model',
    'version': '1.2',
    'lifecycle': 'testing',
    'kind': 'action',
    'generic': False,
    'safety': 'active',
    'category': 'bms',
    'component': ['bms'],
    'batch': False,
    'confirm': 'Write the BMS model into /etc/roboparty/product.json?',
    'timeout_s': 10,
    'inputs': [
        {'name': 'model', 'label': 'BMS 型号（自由文本，留空清除）', 'type': 'text',
         'required': False, 'default': '', 'pattern': '.{1,64}'},
    ],
    'documentation': {
        'title': '组装配置：BMS 型号',
        'criterion': '把输入的 BMS 型号写入 components.bms；留空或 NONE 写入 null（未装 BMS）。',
    },
}


def probe(model=''):
    if os.geteuid() != 0:
        return result('fail', 'Root privileges required')
    model = str(model or '').strip()
    value = {'model': model} if model and model.upper() != 'NONE' else None
    try:
        data = assembly.update({'bms': value})
    except (OSError, ValueError) as exc:
        return result('error', str(exc))
    return result('pass', 'BMS cleared (null)' if value is None else 'BMS model recorded',
                  details=assembly.summary(data))


if __name__ == '__main__':
    print(json.dumps(probe(**plugin_params()), ensure_ascii=False))
