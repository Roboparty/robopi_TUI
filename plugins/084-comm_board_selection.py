#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0
# Copyright (C) 2026 wentywenty

"""Select the communication board (EtherCAT-to-CANFD gateway) in the assembly."""

import json
import os

from loader import assembly
from loader.plugin_helpers import plugin_params, result

PLUGIN = {
    'id': 'RP084',
    'station': ['robopi2', 'rdkx5', 'opi5pro', 'jetson', 'robopi5'],
    'clients': ['tui'],
    'author': 'wentywenty',
    'name': 'Assembly: communication board',
    'version': '1.2',
    'lifecycle': 'testing',
    'kind': 'action',
    'generic': False,
    'safety': 'active',
    'category': 'interfaces',
    'component': ['bsp'],
    'batch': False,
    'confirm': 'Write the communication board model into /etc/roboparty/product.json?',
    'timeout_s': 10,
    'inputs': [
        {'name': 'model', 'label': '通信板型号（自由文本，留空清除）', 'type': 'text',
         'required': False, 'default': '', 'pattern': '.{1,64}'},
    ],
    'documentation': {
        'title': '组装配置：通信板',
        'criterion': '把输入的 EtherCAT-to-CANFD 通信板型号写入 components.comm_board；留空或 NONE 写入 null。',
    },
}


def probe(model=''):
    if os.geteuid() != 0:
        return result('fail', 'Root privileges required')
    model = str(model or '').strip()
    value = {'model': model} if model and model.upper() != 'NONE' else None
    try:
        data = assembly.update({'comm_board': value})
    except (OSError, ValueError) as exc:
        return result('error', str(exc))
    return result('pass', 'Communication board cleared (null)' if value is None
                  else 'Communication board recorded',
                  details=assembly.summary(data))


if __name__ == '__main__':
    print(json.dumps(probe(**plugin_params()), ensure_ascii=False))
