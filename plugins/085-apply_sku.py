#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0
# Copyright (C) 2026 wentywenty

"""Apply a validated SKU to the product identity (one-time factory write)."""

import datetime
import json
import os
from pathlib import Path
import uuid

from loader import assembly, product_profile, skus
from loader.plugin_helpers import atomic_write, plugin_params, result

PRODUCT_FILE = assembly.PRODUCT_FILE
TEMPLATE = Path('/usr/share/roboparty/product-template.json')


def factory_dir():
    boot = Path('/boot/config')
    if os.path.ismount(boot) or os.path.ismount('/boot') or boot.is_dir():
        return boot
    return None


def load_json(path):
    try:
        data = json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def boot_write(path, content):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name('.' + path.name + '.tmp')
    with temporary.open('w', encoding='utf-8') as stream:
        stream.write(content)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, path)


def generation_of(directory, path=None):
    for candidate in (Path(directory) / 'product.json' if directory else None, path):
        data = load_json(candidate) if candidate else None
        if data and isinstance(data.get('generation'), int):
            return data['generation']
    return 0


PLUGIN = {
    'id': 'RP085',
    'station': ['robopi2', 'rdkx5', 'opi5pro', 'jetson', 'robopi5'],
    'clients': ['tui'],
    'author': 'wentywenty',
    'name': 'Apply SKU to product identity',
    'version': '1.4',
    'lifecycle': 'testing',
    'kind': 'action',
    'generic': False,
    'safety': 'active',
    'category': 'system',
    'component': ['bsp'],
    'batch': False,
    'confirm': 'Write the selected SKU as the factory product identity? Do this once.',
    'timeout_s': 10,
    'inputs': [
        {'name': 'sku', 'label': 'SKU 编码', 'type': 'text',
         'required': True, 'pattern': '.{1,64}'},
        {'name': 'force', 'label': '覆盖已有出厂身份', 'type': 'choice',
         'choices': ['no', 'yes'], 'default': 'no', 'required': True},
    ],
    'documentation': {
        'title': '应用 SKU（写产品身份）',
        'criterion': '执行与 RP059 相同的 SKU 和板卡兼容性校验，无需安装运控软件，force 不可跳过；写 /etc/roboparty/product.json，出厂目录可用时另写 /boot/config/product.json，'
                     '包含 product/profile/dof/capabilities/components/factory_id；已有出厂身份默认拒绝覆盖；结果不输出型号。',
    },
}


def probe(sku, force='no', board=None, product_file=PRODUCT_FILE,
          factory=factory_dir(), template=TEMPLATE, require_root=True, now=None):
    if require_root and os.geteuid() != 0:
        return result('fail', 'Root privileges required')
    entry, board, error = skus.select(sku, board)
    if error:
        return error
    product = entry['product']
    generation = generation_of(factory, product_file)
    if generation and str(force).lower() not in ('yes', 'true', '1'):
        return result('needs_review', 'Factory identity already provisioned; set force=yes to replace',
                      details={'generation': generation})
    template_data = load_json(template) or {}
    explicit = template_data.get('capabilities') or {}
    if not isinstance(explicit, dict):
        return result('error', 'Template capabilities must be an object')
    unknown = set(explicit) - set(product_profile.CAPABILITIES)
    if unknown:
        return result('error', 'Unknown template capabilities: ' + ', '.join(sorted(unknown)))
    if any(type(value) is not bool for value in explicit.values()):
        return result('error', 'Template capability values must be booleans')
    capabilities = {**product_profile.PRODUCT_CAPABILITIES.get(product, {}), **explicit}
    components = skus.components(entry)
    dof = sum(entry.get('dof') or [])
    clock = now or datetime.datetime.now(datetime.timezone.utc)
    identity = {
        **template_data,
        'schema': 1,
        'generation': generation + 1,
        'provisioned': True,
        'board': board,
        'product': product,
        'profile': product,
        'sku': entry['sku'],
        'dof': dof,
        'capabilities': capabilities,
        'components': components,
        'factory_id': uuid.uuid4().hex,
        'provisioned_at': clock.isoformat(),
    }
    selected = {
        'schema': 1,
        'generation': identity['generation'],
        'board': board,
        'product': product,
        'profile': product,
        'sku': entry['sku'],
        'dof': dof,
        'capabilities': capabilities,
        'components': components,
    }
    try:
        atomic_write(Path(product_file), json.dumps(selected, ensure_ascii=False, sort_keys=True) + '\n')
        if factory is not None:
            boot_write(Path(factory) / 'product.json',
                       json.dumps(identity, ensure_ascii=False, sort_keys=True) + '\n')
    except OSError as exc:
        return result('error', f'Could not write product identity: {exc}')
    return result('pass', f'SKU {entry["sku"]} applied on {board}',
                  details={'generation': identity['generation'],
                           'factory_id': identity['factory_id'],
                           'product_file': str(product_file),
                           'factory_file': str(Path(factory) / 'product.json') if factory else None,
                           'components': sorted(components)})


if __name__ == '__main__':
    print(json.dumps(probe(**plugin_params()), ensure_ascii=False))
