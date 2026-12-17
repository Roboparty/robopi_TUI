#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0
# Copyright (C) 2026 wentywenty

"""Select the end effector model and count in the assembly record."""

import json
import os

from loader import assembly
from loader.plugin_helpers import plugin_params, result

PLUGIN = {
    'id': 'RP077',
    'station': ['robopi2', 'rdkx5', 'opi5pro', 'jetson', 'robopi5'],
    'clients': ['tui'],
    'author': 'wentywenty',
    'name': 'Assembly: end effector',
    'version': '1.2',
    'lifecycle': 'testing',
    'kind': 'action',
    'generic': False,
    'safety': 'active',
    'category': 'motor',
    'component': ['motor'],
    'batch': False,
    'confirm': 'Write the end effector model/count into /etc/roboparty/product.json?',
    'timeout_s': 10,
    'inputs': [
        {'name': 'model', 'label': '末端执行器型号（自由文本，留空清除）', 'type': 'text',
         'required': False, 'default': '', 'pattern': '.{1,64}'},
        {'name': 'count', 'label': '数量（NONE 时写 0）', 'type': 'integer',
         'default': 2, 'minimum': 0, 'maximum': 4},
    ],
    'documentation': {
        'title': '组装配置：末端执行器',
        'criterion': '把末端执行器型号与数量（自由文本）写入 components.end_effector；'
                     '留空写入 null（无末端），NONE 时数量写 0，其余型号数量 1–4。',
    },
}


def probe(model='', count=2):
    if os.geteuid() != 0:
        return result('fail', 'Root privileges required')
    model = str(model or '').strip()
    value = None
    if model and model.upper() == 'NONE':
        value = {'model': model, 'count': 0}
    elif model:
        amount = int(count)
        if not 1 <= amount <= 4:
            return result('fail', 'End effector count must be 1..4')
        value = {'model': model, 'count': amount}
    try:
        data = assembly.update({'end_effector': value})
    except (OSError, ValueError) as exc:
        return result('error', str(exc))
    return result('pass', 'End effector cleared (null)' if value is None
                  else 'End effector recorded', details=assembly.summary(data))


if __name__ == '__main__':
    print(json.dumps(probe(**plugin_params()), ensure_ascii=False))
