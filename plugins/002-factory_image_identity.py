#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0
# Copyright (C) 2026 wentywenty

"""Validate the immutable image factory snapshot for the running board."""

import json
import os
from pathlib import Path
import re
import shlex
import uuid

from loader.board_context import (NV_TEGRA_RELEASE, board_id, board_model,
                                  normalize_board)
from loader.plugin_helpers import result


PLUGIN = {
    'id': 'RP002',
    'station': ['robopi2', 'rdkx5', 'opi5pro', 'jetson'],
    'clients': ['tui', 'csharp'],
    'author': 'wentywenty',
    'name': 'Factory image identity',
    'version': '1.2',
    'lifecycle': 'testing',
    'safety': 'passive',
    'category': 'system',
    'component': ['bsp'],
    'requires': [],
    'timeout_s': 5,
    'documentation': {
        'title': '镜像出厂身份',
        'criterion': 'Armbian 镜像动态核对 `/etc/armbian-image-release`（VENDOR 为 robo-os，兼容旧值 roboparty-os）；Jetson 镜像核对 `/etc/nv_tegra_release`、`/etc/roboos/env` 与设备树型号。',
    },
}


RELEASE = Path('/etc/armbian-image-release')
BOARD_RELEASE = Path('/etc/armbian-release')
ROBOOS_ENV = Path('/etc/roboos/env')
MODEL = Path('/proc/device-tree/model')
APPROVED = Path('/etc/roboparty/factory-image.json')
REQUIRED = ('BOARD', 'VENDOR', 'VERSION', 'REVISION', 'KERNEL_TARGET',
            'BUILD_REPOSITORY_COMMIT', 'IMAGE_UUID', 'EXTENSIONS')


def read_fields(path):
    fields = {}
    for line in Path(path).read_text(encoding='utf-8').splitlines():
        key, separator, raw = line.partition('=')
        key = key.strip()
        if not separator or not key or key.startswith('#'):
            continue
        try:
            values = shlex.split(raw, comments=True)
        except ValueError as exc:
            raise ValueError(f'Invalid release field {key}: {exc}') from exc
        if not values:
            values = ['']
        if len(values) != 1 or key in fields:
            raise ValueError(f'Invalid or duplicate release field {key}')
        fields[key] = values[0]
    return fields


def kernel_variant(release):
    release = str(release).lower()
    for variant in ('vendor-rt', 'vendor', 'current', 'edge', 'legacy'):
        if variant in release:
            return variant
    return ''


def load_manifest(path, board):
    if path is None:
        return None
    path = Path(path)
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except FileNotFoundError:
        return None
    if not isinstance(data, dict):
        raise ValueError('Approved image manifest must be a JSON object')
    for key in ('by_board', 'boards'):
        if isinstance(data.get(key), dict):
            expected = data[key].get(board)
            return expected if isinstance(expected, dict) else None
    return data


def _parse_tegra_release(path):
    raw = Path(path).read_text(encoding='utf-8', errors='replace')
    info = {'raw': raw.strip()}
    for line in raw.splitlines():
        line = line.strip()
        if line.startswith('# R'):
            m = re.search(r'#\s*(R\d+)\s*\(([^)]+)\)', line)
            if m:
                info['l4t_release'] = m.group(1)
            for key in ('REVISION', 'GCID', 'BOARD', 'EABI', 'DATE'):
                km = re.search(rf'{key}:\s*([^,]+)', line)
                if km:
                    info[key.lower()] = km.group(1).strip()
        elif line.startswith('# KERNEL_VARIANT:'):
            info['kernel_variant'] = line.split(':', 1)[1].strip()
        elif '=' in line and not line.startswith('#'):
            k, _, v = line.partition('=')
            info[k.strip().lower()] = v.strip()
    return info


def _probe_jetson(tegra_release, roboos_env, model, uname):
    tegra = _parse_tegra_release(tegra_release)
    env = {}
    if Path(roboos_env).is_file():
        try:
            env = read_fields(roboos_env)
        except (OSError, ValueError):
            env = {}
    dt_model = board_model(model)
    checks = [
        {'check': 'l4t_release', 'expected': 'present',
         'actual': tegra.get('l4t_release', ''), 'ok': bool(tegra.get('l4t_release'))},
        {'check': 'revision', 'expected': 'present',
         'actual': tegra.get('revision', ''), 'ok': bool(tegra.get('revision'))},
        {'check': 'model', 'expected': 'present',
         'actual': dt_model, 'ok': bool(dt_model)},
    ]
    mismatches = {c['check']: {'expected': c['expected'], 'actual': c['actual']}
                  for c in checks if not c['ok']}
    l4t_tag = f"{tegra.get('l4t_release', '')}.{tegra.get('revision', '')}".strip('.')
    details = {
        'image_family': 'jetson',
        'board': 'jetson',
        'model': dt_model,
        'l4t_release': tegra.get('l4t_release', ''),
        'l4t_revision': tegra.get('revision', ''),
        'gcid': tegra.get('gcid', ''),
        'build_date': tegra.get('date', ''),
        'kernel_variant': tegra.get('kernel_variant', ''),
        'kernel': uname().release,
        'roboos_env': env,
        'checks': checks,
        'mismatches': mismatches,
    }
    return result('fail' if mismatches else 'pass',
                  f'Jetson L4T {l4t_tag} ({dt_model})' if not mismatches
                  else 'Jetson image identity incomplete',
                  details=details)


def probe(release=RELEASE, board_release=BOARD_RELEASE, model=MODEL,
          manifest=APPROVED, uname=os.uname,
          tegra_release=NV_TEGRA_RELEASE, roboos_env=ROBOOS_ENV):
    if not Path(release).is_file() and Path(release) == RELEASE and Path(tegra_release).is_file():
        return _probe_jetson(tegra_release, roboos_env, model, uname)
    try:
        snapshot = read_fields(release)
    except OSError as exc:
        return result('fail', f'Cannot read factory image identity: {exc}')
    except ValueError as exc:
        return result('error', f'Invalid factory image identity: {exc}')
    try:
        board, source = board_id(board_release, model)
        approved = load_manifest(manifest, board)
    except (OSError, ValueError) as exc:
        return result('error', f'Could not load the approved image identity: {exc}')

    checks = []
    mismatches = {}

    def check(name, expected, actual, ok=None):
        passed = actual == expected if ok is None else ok
        row = {'check': name, 'expected': expected, 'actual': actual, 'ok': passed}
        checks.append(row)
        if not passed:
            mismatches[name] = {'expected': expected, 'actual': actual}

    if approved is not None:
        mode = 'approved-manifest'
        for key in REQUIRED:
            if key in approved:
                check(key, approved[key], snapshot.get(key))
        check('BOARD', board, normalize_board(snapshot.get('BOARD', '')),
              normalize_board(snapshot.get('BOARD', '')) == board)
    else:
        mode = 'consistency'
        for key in REQUIRED:
            check(key, 'present', snapshot.get(key), key in snapshot)
        if not mismatches:
            check('BOARD', board, normalize_board(snapshot['BOARD']),
                  normalize_board(snapshot['BOARD']) == board)
            expected_vendors = ('roboparty-os', 'robo-os')
            check('VENDOR', ' or '.join(expected_vendors), snapshot['VENDOR'],
                  snapshot['VENDOR'] in expected_vendors)
            check('REVISION', snapshot['VERSION'], snapshot['REVISION'])
            variant = kernel_variant(uname().release)
            targets = [item.strip() for item in snapshot['KERNEL_TARGET'].split(',')]
            check('KERNEL_TARGET', f'contains {variant}' if variant else 'any',
                  snapshot['KERNEL_TARGET'], not variant or variant in targets)
            commit = snapshot['BUILD_REPOSITORY_COMMIT']
            check('BUILD_REPOSITORY_COMMIT', 'git hash or d_e_a_d_b_e_e_f', commit,
                  bool(re.fullmatch(r'[0-9a-fA-F]{7,40}(?:-dirty)?', commit)
                       or commit == 'd_e_a_d_b_e_e_f'))
            try:
                uuid.UUID(snapshot['IMAGE_UUID'])
                valid_uuid = True
            except ValueError:
                valid_uuid = False
            check('IMAGE_UUID', 'UUID', snapshot['IMAGE_UUID'], valid_uuid)

    details = {'snapshot': snapshot, 'checks': checks, 'mode': mode,
               'board': board, 'board_source': source,
               'kernel': uname().release, 'mismatches': mismatches}
    return result('fail' if mismatches else 'pass',
                  'Factory image identity mismatch' if mismatches
                  else f'Factory image identity is valid for {board}',
                  details=details)


if __name__ == '__main__':
    print(json.dumps(probe(), ensure_ascii=False))
