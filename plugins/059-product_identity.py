#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0
# Copyright (C) 2026 wentywenty

"""Validate one SKU entry from the private catalog (read-only)."""

import json

from loader import skus
from loader.plugin_helpers import plugin_params, result

PLUGIN = {
    'id': 'RP059',
    'station': ['robopi2', 'rdkx5', 'opi5pro', 'jetson', 'robopi5'],
    'clients': ['tui', 'csharp'],
    'author': 'wentywenty',
    'name': 'SKU JSON validation',
    'version': '2.4',
    'lifecycle': 'testing',
    'kind': 'test',
    'generic': False,
    'safety': 'query',
    'category': 'system',
    'component': ['bsp'],
    'batch': False,
    'timeout_s': 10,
    'inputs': [
        {'name': 'sku', 'label': 'SKU 编码', 'type': 'text',
         'required': True, 'pattern': '.{1,64}'},
    ],
    'documentation': {
        'title': 'SKU JSON 校验',
        'criterion': '与 RP085 共用 SKU 校验，检查结构及板卡与产品的兼容性，无需安装运控软件；'
                     '只读，不写 /etc 或 /boot，结果不输出任何型号。目录未安装为 needs_review。',
    },
}


def probe(sku, board=None):
    entry, board, error = skus.select(sku, board)
    if error:
        return error
    sku, product = entry['sku'], entry['product']
    components = skus.components(entry)
    return result('pass', f'SKU {sku} is valid for {board}',
                  details={'sku': sku, 'board': board, 'product': product,
                           'dof': sum(entry.get('dof') or []),
                           'components': sorted(components)})


if __name__ == '__main__':
    print(json.dumps(probe(**plugin_params()), ensure_ascii=False))
