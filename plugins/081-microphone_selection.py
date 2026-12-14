#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0
# Copyright (C) 2026 wentywenty

"""Record the microphone model in the product assembly record."""

import json
import os

from loader import assembly
from loader.plugin_helpers import plugin_params, result

PLUGIN = {
    'id': 'RP081',
    'station': ['robopi2', 'rdkx5', 'opi5pro', 'jetson', 'robopi5'],
    'clients': ['tui'],
    'author': 'wentywenty',
    'name': 'Assembly: microphone',
    'version': '1.2',
    'lifecycle': 'testing',
    'kind': 'action',
    'generic': False,
    'safety': 'active',
    'category': 'interfaces',
    'component': ['bsp'],
    'batch': False,
    'confirm': 'Write the microphone model into /etc/roboparty/product.json?',
    'timeout_s': 10,
    'inputs': [
        {'name': 'model', 'label': '麦克风型号/接口（自由文本，留空清除）', 'type': 'text',
         'default': '', 'required': False, 'pattern': '.{1,64}'},
    ],
    'documentation': {
        'title': '组装配置：麦克风',
        'criterion': '把麦克风型号或接口（自由文本）写入 components.microphone；留空写入 null（未安装）。',
    },
}


def probe(model=''):
    if os.geteuid() != 0:
        return result('fail', 'Root privileges required')
    model = str(model or '').strip()
    value = {'model': model} if model else None
    try:
        data = assembly.update({'microphone': value})
    except (OSError, ValueError) as exc:
        return result('error', str(exc))
    message = 'Microphone recorded' if model else 'Microphone cleared (null)'
    return result('pass', message, details=assembly.summary(data))


if __name__ == '__main__':
    print(json.dumps(probe(**plugin_params()), ensure_ascii=False))
