#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0
# Copyright (C) 2026 wentywenty

"""Select the camera model in the product assembly record."""

import json
import os

from loader import assembly
from loader.plugin_helpers import plugin_params, result

PLUGIN = {
    'id': 'RP079',
    'station': ['robopi2', 'rdkx5', 'opi5pro', 'jetson', 'robopi5'],
    'clients': ['tui'],
    'author': 'wentywenty',
    'name': 'Assembly: camera model',
    'version': '1.2',
    'lifecycle': 'testing',
    'kind': 'action',
    'generic': False,
    'safety': 'active',
    'category': 'interfaces',
    'component': ['bsp'],
    'batch': False,
    'confirm': 'Write the camera model into /etc/roboparty/product.json?',
    'timeout_s': 10,
    'inputs': [
        {'name': 'model', 'label': '相机型号（自由文本，留空清除）', 'type': 'text',
         'required': False, 'default': '', 'pattern': '.{1,64}'},
    ],
    'documentation': {
        'title': '组装配置：相机型号',
        'criterion': '把输入的相机型号写入 components.camera；留空或 NONE 写入 null。',
    },
}


def probe(model=''):
    if os.geteuid() != 0:
        return result('fail', 'Root privileges required')
    model = str(model or '').strip()
    value = {'model': model} if model and model.upper() != 'NONE' else None
    try:
        data = assembly.update({'camera': value})
    except (OSError, ValueError) as exc:
        return result('error', str(exc))
    return result('pass', 'Camera model recorded' if value else 'Camera cleared (null)',
                  details=assembly.summary(data))


if __name__ == '__main__':
    print(json.dumps(probe(**plugin_params()), ensure_ascii=False))
