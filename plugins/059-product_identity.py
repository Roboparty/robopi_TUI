#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0
# Copyright (C) 2026 wentywenty

"""Validate one SKU entry from the private catalog (read-only)."""

import json
import platform

from loader import skus
from loader.board_context import board_id, normalize_board
from loader.plugin_helpers import plugin_params, result

PLUGIN = {
    'id': 'RP059',
    'station': ['robopi2', 'rdkx5', 'opi5pro', 'jetson', 'robopi5'],
    'clients': ['tui', 'csharp'],
    'author': 'wentywenty',
    'name': 'SKU JSON validation',
    'version': '2.3',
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
        'criterion': '读取私有 skus.json，校验所选 SKU 的结构、字段完整性、产品合法性和声明的板卡；'
                     '只读，不写 /etc 或 /boot，结果不输出任何型号。目录未安装为 needs_review。',
    },
}


def probe(sku, board=None):
    sku = str(sku or '').strip()
    if not sku:
        return result('fail', 'SKU code must not be empty')
    try:
        catalog = skus.load()
    except ValueError as exc:
        return result('needs_review', str(exc))
    entry = skus.find(sku, catalog)
    if entry is None:
        return result('fail', f'Unknown SKU: {sku}')
    problems = skus.validate({'schema': 1, 'skus': [entry]})
    if problems:
        return result('fail', '; '.join(problems), details={'sku': sku})
    board = normalize_board(board or board_id()[0] or platform.machine())
    if board in ('x8664', 'amd64'):
        board = 'x86_64'
    product = str(entry.get('product') or '')
    if product not in skus.PRODUCTS:
        return result('fail', f'Unsupported product: {product}', details={'sku': sku})
    declared = {normalize_board(item) for item in entry.get('boards') or []}
    if declared and board not in declared:
        return result('needs_review', f'SKU {sku} is not declared for board {board}',
                      details={'sku': sku, 'board': board})
    components = skus.components(entry)
    return result('pass', f'SKU {sku} is valid for {board}',
                  details={'sku': sku, 'board': board, 'product': product,
                           'dof': sum(entry.get('dof') or []),
                           'components': sorted(components)})


if __name__ == '__main__':
    print(json.dumps(probe(**plugin_params()), ensure_ascii=False))
