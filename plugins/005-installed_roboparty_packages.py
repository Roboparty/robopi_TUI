#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0
# Copyright (C) 2026 wentywenty

"""List installed RoboParty packages and their versions."""

import json
import subprocess

from loader import deb_assets

from loader.plugin_helpers import result


PLUGIN = {
    'id': 'RP005',
    'station': ['robopi2', 'rdkx5', 'opi5pro', 'jetson'],
    'clients': ['tui', 'csharp'],
    'author': 'wentywenty',
    'name': 'Installed RoboParty packages',
    'version': '1.1',
    'lifecycle': 'testing',
    'generic': True,
    'safety': 'passive',
    'category': 'system',
    'component': ['bsp'],
    'requires': [],
    'timeout_s': 10,
    'documentation': {
        'title': '已安装 RoboParty 包',
        'criterion': '列出 `roboparty-*`、`robopi-*` 包及其版本；`roboparty-base` 缺失为 fail；核心包（base/motors/inference/rp-server/deploy/start/description/tui）缺失为 needs_review。',
    },
}


def probe(query=None):
    if query is None:
        query = lambda: subprocess.run(
            ['dpkg-query', '-W', '-f=${binary:Package}\t${Version}\t${Status}\n'],
            capture_output=True, text=True, timeout=5, check=False)
    try:
        completed = query()
    except (OSError, subprocess.TimeoutExpired) as exc:
        return result('error', f'Could not list installed packages: {exc}')
    if completed.returncode:
        return result('error', 'dpkg-query failed',
                      details={'diagnostic': completed.stderr.strip()[:300]})
    packages = []
    for line in completed.stdout.splitlines():
        parts = line.split('\t')
        if len(parts) == 3 and parts[2] == 'install ok installed':
            name = parts[0].split(':', 1)[0]
            if name.startswith(('roboparty-', 'robopi-')):
                packages.append({'name': name, 'version': parts[1]})
    packages.sort(key=lambda item: item['name'])
    names = {item['name'] for item in packages}
    core_missing = [name for name in deb_assets.CORE_PACKAGES if name not in names]
    details = {'packages': packages, 'required': 'roboparty-base',
               'core_expected': list(deb_assets.CORE_PACKAGES),
               'core_missing': core_missing}
    if 'roboparty-base' not in names:
        return result('fail', 'roboparty-base is not installed',
                      value=len(packages), unit='packages', details=details)
    if core_missing:
        return result('needs_review',
                      f'{len(packages)} package(s); missing core: ' + ', '.join(core_missing),
                      value=len(packages), unit='packages', details=details)
    return result('pass', f'{len(packages)} RoboParty package(s) installed, core complete',
                  value=len(packages), unit='packages', details=details)


if __name__ == '__main__':
    print(json.dumps(probe(), ensure_ascii=False))
