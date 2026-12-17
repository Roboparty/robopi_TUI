# SPDX-License-Identifier: GPL-3.0
# Copyright (C) 2026 wentywenty

"""Assembly (component) configuration stored in /etc/roboparty/product.json.

The product identity written by RP059 is the parent record; this module only
adds the component selection under `components` and never reads the deployed
robot.yaml.
"""

import json
import os
from pathlib import Path

from loader.plugin_helpers import atomic_write

PRODUCT_FILE = Path(os.environ.get('ROBOPARTY_PRODUCT_FILE', '/etc/roboparty/product.json'))

# Component models are free text on purpose: the supported-hardware roster is
# not part of this package, so it never shows up in the UI, results or source.


def load(path=PRODUCT_FILE):
    try:
        data = json.loads(Path(path).read_text(encoding='utf-8'))
    except FileNotFoundError as exc:
        raise ValueError('product identity missing; run RP059 first') from exc
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f'invalid product identity: {exc}') from exc
    if not isinstance(data, dict) or not data.get('provisioned', True):
        raise ValueError('product identity is not provisioned')
    return data


def components(data=None, path=PRODUCT_FILE):
    data = load(path) if data is None else data
    value = data.get('components')
    return value if isinstance(value, dict) else {}


def update(fields, path=PRODUCT_FILE):
    """Merge one component section and write the parent record atomically."""
    data = load(path)
    comps = data.setdefault('components', {})
    if not isinstance(comps, dict):
        comps = {}
        data['components'] = comps
    comps.update(fields)
    atomic_write(Path(path), json.dumps(data, ensure_ascii=False, sort_keys=True) + '\n')
    return data


def validate(data=None, path=PRODUCT_FILE):
    """Return a list of problems in the parent assembly record."""
    data = load(path) if data is None else data
    comps = components(data, path)
    problems = []
    imu = comps.get('imu')
    if isinstance(imu, dict) and not str(imu.get('model') or '').strip():
        problems.append('imu model is empty')
    bms = comps.get('bms')
    if isinstance(bms, dict) and not str(bms.get('model') or '').strip():
        problems.append('bms model is empty')
    effector = comps.get('end_effector')
    if effector is not None:
        if not isinstance(effector, dict):
            problems.append('end effector must be an object or null')
        elif not str(effector.get('model') or '').strip():
            problems.append('end effector model is empty')
        elif effector.get('model').upper() == 'NONE':
            if effector.get('count', 0) != 0:
                problems.append('end effector count must be 0 when model is NONE')
        else:
            count = effector.get('count', 1)
            if type(count) is not int or not 1 <= count <= 4:
                problems.append('end effector count must be 1..4')
    dof = comps.get('dof')
    arms = None
    if dof is not None:
        if not isinstance(dof, dict):
            problems.append('dof must be an object or null')
        else:
            arms = dof.get('arms')
            if (not isinstance(arms, list)
                    or any(type(value) is not int or not 1 <= value <= 12 for value in arms)):
                problems.append('dof arms are invalid')
                arms = None
            elif dof.get('total') != sum(arms):
                problems.append('dof total does not match arm sum')
            if arms and data.get('dof') and int(data['dof']) != sum(arms):
                problems.append('product dof does not match arm sum')
    motor = comps.get('motor')
    models = buses = None
    if motor is not None:
        if not isinstance(motor, dict):
            problems.append('motor must be an object or null')
        else:
            models = motor.get('models')
            buses = motor.get('buses')
            if (not isinstance(models, list) or not models
                    or any(not isinstance(model, str) or not model.strip() for model in models)):
                problems.append('motor models are missing')
                models = None
            if (not isinstance(buses, list) or not buses
                    or not all(isinstance(bus, str) and bus for bus in buses)):
                problems.append('motor buses are missing')
                buses = None
            if models and buses and len(models) != len(buses):
                problems.append('motor model count does not match bus count')
            if models and arms and len(models) != len(arms):
                problems.append('motor count does not match dof arm count')
    for key, label in (('camera', 'camera'), ('lidar', 'lidar'),
                       ('comm_board', 'communication board')):
        value = comps.get(key)
        if isinstance(value, dict) and not str(value.get('model') or '').strip():
            problems.append(f'{label} model is empty')
    head = comps.get('head')
    if head is not None:
        if not isinstance(head, dict) or not str(head.get('model') or '').strip():
            problems.append('head motor model is empty')
        else:
            axes = head.get('axes', 2)
            if type(axes) is not int or not 0 <= axes <= 4:
                problems.append('head axes must be 0..4')
            elif head.get('model').upper() == 'NONE' and axes != 0:
                problems.append('head axes must be 0 when model is NONE')
    microphone = comps.get('microphone')
    if isinstance(microphone, dict) and not str(microphone.get('model') or '').strip():
        problems.append('microphone model is empty')
    sensors = comps.get('sensors')
    if sensors is not None:
        if not isinstance(sensors, list):
            problems.append('other sensors must be a list or null')
        else:
            for entry in sensors:
                if (not isinstance(entry, dict)
                        or not str(entry.get('type') or '').strip()
                        or not str(entry.get('model') or '').strip()):
                    problems.append('other sensors need non-empty type and model')
                    break
    if not str(data.get('sku') or '').strip():
        problems.append('sku is empty')
    return problems


def summary(data=None, path=PRODUCT_FILE):
    """Result-details view of the assembly record.

    Model designations are never echoed: the SKU catalog may be commercially
    sensitive, and plugin results end up in logs and exported reports.
    """
    data = load(path) if data is None else data
    comps = components(data, path)
    dof = comps.get('dof') or {}
    motor = comps.get('motor') or {}
    head = comps.get('head') or {}
    return {
        'product': data.get('product'),
        'sku': data.get('sku'),
        'dof': dof,
        'buses': motor.get('buses') or [],
        'motor_count': len(motor.get('models') or []),
        'head_axes': head.get('axes'),
        'components': sorted(name for name, value in comps.items() if value is not None),
    }
