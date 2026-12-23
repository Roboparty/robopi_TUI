#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0
# Copyright (C) 2026 wentywenty

"""Read-only consistency check of the product assembly record."""

import json

from loader import assembly, skus
from loader.plugin_helpers import result

PLUGIN = {
    'id': 'RP078',
    'station': ['robopi2', 'rdkx5', 'opi5pro', 'jetson', 'robopi5'],
    'clients': ['tui', 'csharp'],
    'author': 'wentywenty',
    'name': 'Assembly consistency',
    'version': '2.0',
    'lifecycle': 'testing',
    'kind': 'test',
    'generic': False,
    'safety': 'query',
    'category': 'motor',
    'component': ['motor', 'bsp'],
    'batch': False,
    'timeout_s': 10,
    'documentation': {
        'title': '组装配置一致性',
        'criterion': '只读校验运行配置。组件格式或数量错误为 FAIL；与 SKU 目录一致为 PASS；'
                     '合法增删或换型、未初始化及无法核对 SKU 时需复核。未安装可用 NONE、null 或省略表示。'
                     '只报告变化的组件名，不输出型号，不检测实物。',
    },
}


def probe():
    try:
        data = assembly.load()
    except assembly.InvalidIdentity as exc:
        return result('fail', str(exc))
    except ValueError as exc:
        return result('needs_review', str(exc))
    problems = assembly.validate(data)
    if problems:
        return result('fail', '; '.join(problems))
    if not (data.get('sku') or '').strip():
        return result('needs_review', 'SKU missing; validate with RP059, then apply with RP085')
    details = assembly.summary(data)
    try:
        changed = skus.mismatch(data)
    except ValueError as exc:
        return result('needs_review', f'Cannot compare assembly with SKU: {exc}', details=details)
    details['changed_components'] = changed
    if changed:
        return result('needs_review', 'Components differ from SKU: ' + ', '.join(changed),
                      details=details)
    return result('pass', 'assembly record is consistent', details=details)


if __name__ == '__main__':
    print(json.dumps(probe(), ensure_ascii=False))
