# SPDX-License-Identifier: GPL-3.0
# Copyright (C) 2026 wentywenty

"""SKU catalog format and loader.

The catalog itself may be commercially sensitive: it is not shipped in the
package. Install it privately at /etc/roboparty/skus.json (0600) or point
ROBOPARTY_SKUS_FILE at it. /usr/share/roboparty/skus.json is only a placeholder.
"""

import json
import os
from pathlib import Path
import platform

from loader.board_context import board_id, normalize_board
from loader.plugin_helpers import result

ENV_FILE = 'ROBOPARTY_SKUS_FILE'
SYSTEM_FILE = Path('/etc/roboparty/skus.json')
SHARE_FILE = Path('/usr/share/roboparty/skus.json')
PRODUCTS = ('rpo', 'rp1', 'rp1_24dof', 'rpo-sim', 'rp1-sim')
BOARD_PRODUCTS = {'rdkx5': {'rpo'}, 'robopi2': {'rp1', 'rp1_24dof'}}
FIELDS = {'sku', 'description', 'product', 'boards', 'dof', 'motor', 'imu', 'bms',
          'end_effector', 'camera', 'lidar', 'comm_board', 'head', 'microphone', 'sensors'}


def catalog_file(path=None):
    explicit = path or os.environ.get(ENV_FILE) or ''
    candidates = [explicit, str(SYSTEM_FILE), str(SHARE_FILE)]
    for value in candidates:
        if value and Path(value).is_file():
            return Path(value)
    return None


def load(path=None):
    file = catalog_file(path)
    if file is None:
        raise ValueError('SKU catalog is not installed')
    try:
        data = json.loads(file.read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f'invalid SKU catalog: {exc}') from exc
    if not isinstance(data, dict) or data.get('schema') != 1:
        raise ValueError('SKU catalog must be a schema 1 object')
    skus = data.get('skus')
    if not isinstance(skus, list) or not skus:
        raise ValueError('SKU catalog has no skus')
    return data


def _component_model(entry, key, problems):
    value = entry.get(key)
    if value is None:
        return
    model = value.get('model') if isinstance(value, dict) else value
    if not isinstance(model, str) or not model.strip():
        problems.append(f'{entry.get("sku")}: {key} model is empty')


def validate(catalog=None, path=None):
    data = load(path) if catalog is None else catalog
    skus = data.get('skus')
    problems = []
    seen = set()
    for entry in skus:
        if not isinstance(entry, dict):
            problems.append('SKU entry must be an object')
            continue
        unknown = set(entry) - FIELDS
        if unknown:
            problems.append('unknown SKU fields: ' + ', '.join(sorted(unknown)))
        code = entry.get('sku')
        if not isinstance(code, str) or not code.strip():
            problems.append('SKU entry has no sku code')
            continue
        if code in seen:
            problems.append(f'duplicate SKU: {code}')
        seen.add(code)
        product = entry.get('product')
        if product not in PRODUCTS:
            problems.append(f'{code}: unsupported product {product!r}')
        boards = entry.get('boards')
        if boards is not None and (not isinstance(boards, list) or not boards
                                   or any(not isinstance(board, str) or not board.strip()
                                          for board in boards)):
            problems.append(f'{code}: boards must be a non-empty list of board ids when set')
        arms = entry.get('dof')
        if arms is not None:
            if (not isinstance(arms, list)
                    or any(type(value) is not int or not 1 <= value <= 12 for value in arms)):
                problems.append(f'{code}: dof must be a list of 1..12 or null')
        motor = entry.get('motor')
        if motor is not None:
            if not isinstance(motor, dict):
                problems.append(f'{code}: motor must be an object or null')
            else:
                models = motor.get('models')
                buses = motor.get('buses')
                if (not isinstance(models, list) or not models
                        or any(not isinstance(model, str) or not model.strip()
                               for model in models)):
                    problems.append(f'{code}: motor models are invalid')
                if (not isinstance(buses, list) or not buses
                        or any(not isinstance(bus, str) or not bus for bus in buses)):
                    problems.append(f'{code}: motor buses are invalid')
                if (isinstance(models, list) and isinstance(buses, list)
                        and len(models) != len(buses)):
                    problems.append(f'{code}: motor models/buses length mismatch')
                if (isinstance(models, list) and isinstance(arms, list)
                        and len(models) != len(arms)):
                    problems.append(f'{code}: motor count does not match dof')
        _component_model(entry, 'imu', problems)
        _component_model(entry, 'bms', problems)
        _component_model(entry, 'camera', problems)
        _component_model(entry, 'lidar', problems)
        _component_model(entry, 'comm_board', problems)
        head = entry.get('head')
        if head is not None:
            if not isinstance(head, dict):
                problems.append(f'{code}: head must be an object or null')
            elif not isinstance(head.get('model'), str) or not head['model'].strip():
                problems.append(f'{code}: head motor model is empty')
            else:
                axes = head.get('axes', 2)
                if type(axes) is not int or not 0 <= axes <= 4:
                    problems.append(f'{code}: head axes must be 0..4')
        effector = entry.get('end_effector')
        if effector is not None:
            if not isinstance(effector, dict):
                problems.append(f'{code}: end effector must be an object or null')
            elif not isinstance(effector.get('model'), str) or not effector['model'].strip():
                problems.append(f'{code}: end effector model is empty')
            elif effector['model'].upper() == 'NONE':
                if effector.get('count', 0) != 0:
                    problems.append(f'{code}: end effector count must be 0 when model is NONE')
            else:
                count = effector.get('count', 1)
                if type(count) is not int or not 1 <= count <= 4:
                    problems.append(f'{code}: end effector count must be 1..4')
    return problems


def find(code, catalog=None):
    data = load() if catalog is None else catalog
    for entry in data.get('skus', []):
        if isinstance(entry, dict) and entry.get('sku') == code:
            return entry
    return None


def _board_name(name):
    board = normalize_board(name)
    return 'x86_64' if board in ('x8664', 'amd64') else board


def select(sku, board=None):
    """Use exactly the same preflight for validation and factory writes."""
    sku = str(sku or '').strip()
    board = _board_name(board or board_id()[0] or platform.machine())
    details = {'sku': sku, 'board': board}

    def reject(message, status='needs_review'):
        return None, board, result(status, message, details=details)

    if not sku:
        return reject('SKU code must not be empty', 'fail')
    try:
        catalog = load()
    except ValueError as exc:
        return reject(str(exc))
    matches = [item for item in catalog['skus'] if isinstance(item, dict) and item.get('sku') == sku]
    if not matches:
        return reject(f'Unknown SKU: {sku}', 'fail')
    problems = validate({'schema': 1, 'skus': matches})
    if problems:
        return reject('; '.join(problems), 'fail')
    entry = matches[0]
    product = entry['product']
    declared = {_board_name(item) for item in entry.get('boards') or []}
    if declared and board not in declared:
        return reject(f'SKU {sku} is not declared for board {board}')
    if board in BOARD_PRODUCTS and product not in BOARD_PRODUCTS[board]:
        return reject(f'Product {product} is not supported on board {board}')
    # Provisioning precedes motion software installation. Use only the catalog and board.
    if board != 'x86_64' and board not in BOARD_PRODUCTS and not declared:
        head = entry.get('head')
        motion = entry.get('motor') or entry.get('dof') or (head and head.get('axes', 2))
        if motion or board not in ('jetson', 'opi5pro', 'robopi5'):
            return reject(f'No compatibility rule for {board}; declare boards in the SKU')
    return entry, board, None


def components(entry):
    """Build the assembly `components` block from a catalog entry."""
    comps = {}
    if entry.get('imu') is not None:
        imu = entry['imu']
        comps['imu'] = imu if isinstance(imu, dict) else {'model': imu}
    for key in ('bms', 'camera', 'lidar', 'comm_board'):
        value = entry.get(key)
        if value is not None:
            comps[key] = value if isinstance(value, dict) else {'model': value}
    if entry.get('head') is not None:
        comps['head'] = entry['head']
    if entry.get('end_effector') is not None:
        comps['end_effector'] = entry['end_effector']
    if entry.get('microphone') is not None:
        mic = entry['microphone']
        comps['microphone'] = mic if isinstance(mic, dict) else {'model': mic}
    if entry.get('sensors') is not None:
        comps['sensors'] = entry['sensors']
    if entry.get('dof') is not None:
        comps['dof'] = {'arms': entry['dof'], 'total': sum(entry['dof'])}
    if entry.get('motor') is not None:
        comps['motor'] = entry['motor']
    return comps


def _installed(value):
    """Compare the catalog and component editors' encodings of absent hardware."""
    if value is None or value == []:
        return None
    if isinstance(value, dict) and str(value.get('model', '')).strip().upper() == 'NONE':
        return None
    return value


def mismatch(data):
    """Return changed names only. An unavailable reference cannot establish a match."""
    code = data['sku']
    matches = [item for item in load()['skus']
               if isinstance(item, dict) and item.get('sku') == code]
    if not matches:
        raise ValueError('SKU not found in catalog')
    if len(matches) != 1:
        raise ValueError('Duplicate SKU in catalog')
    if validate({'schema': 1, 'skus': matches}):
        raise ValueError('Invalid catalog entry for this SKU')
    entry = matches[0]
    expected = components(entry)
    current = data.get('components', {})
    changed = [key for key in expected.keys() | current.keys()
               if _installed(current.get(key)) != _installed(expected.get(key))]
    if 'product' in data and data['product'] != entry['product']:
        changed.append('product')
    return sorted(changed)
