#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0
# Copyright (C) 2026 wentywenty

"""Validate the private SKU catalog structure without echoing its contents."""

import json

from loader import skus
from loader.plugin_helpers import result

PLUGIN = {
    'id': 'RP083',
    'station': ['robopi2', 'rdkx5', 'opi5pro', 'jetson', 'robopi5'],
    'clients': ['tui', 'csharp'],
    'author': 'wentywenty',
    'name': 'SKU catalog validation',
    'version': '1.2',
    'lifecycle': 'testing',
    'kind': 'test',
    'generic': False,
    'safety': 'query',
    'category': 'system',
    'component': ['bsp'],
    'batch': False,
    'timeout_s': 10,
    'documentation': {
        'title': 'SKU 目录校验',
        'criterion': '读取私有 skus.json，校验 schema、SKU 唯一性、板卡/产品、DOF/电机/组件字段；'
                     '只报告问题数量，不输出 SKU 编码或任何型号。目录未安装为 needs_review。',
    },
}


def probe():
    try:
        data = skus.load()
    except ValueError as exc:
        return result('needs_review', str(exc))
    problems = skus.validate(data)
    if problems:
        return result('fail', f'{len(problems)} catalog issue(s)', details={'count': len(problems)})
    return result('pass', f'{len(data.get("skus", []))} SKU(s) valid',
                  value=len(data.get('skus', [])), unit='skus')


if __name__ == '__main__':
    print(json.dumps(probe(), ensure_ascii=False))
