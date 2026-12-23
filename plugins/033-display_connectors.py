#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0
# Copyright (C) 2026 wentywenty

"""Read DRM connector state and advertised modes."""

import json
from pathlib import Path
import subprocess

from loader.board_context import image_family
from loader.plugin_helpers import read_text, result


PLUGIN = {
    'id': 'RP033',
    'station': ['robopi2', 'rdkx5', 'opi5pro', 'jetson'],
    'clients': ['tui', 'csharp'],
    'author': 'wentywenty',
    'name': 'Display connector inventory',
    'version': '1.1',
    'lifecycle': 'testing',
    'generic': True,
    'kind': 'test',
    'category': 'display',
    'component': ['bsp'],
    'safety': 'passive',
    'requires': [],
    'timeout_s': 5,
    'documentation': {
        'title': 'DRM 连接与模式',
        'criterion': '只读连接状态与支持的分辨率；Jetson 平台上若无 DRM 接口则检查 nv-load-display-modules.service 状态以定位根因。',
    },
}


DRM_ROOT = Path('/sys/class/drm')


def _service_state(unit):
    try:
        completed = subprocess.run(['systemctl', 'is-active', unit],
                                   capture_output=True, text=True, timeout=3, check=False)
        return (completed.stdout or completed.stderr).strip()
    except (OSError, subprocess.TimeoutExpired):
        return ''


def probe(root=DRM_ROOT):
    connectors = []
    for path in sorted(root.glob('card*-*/status')):
        connectors.append({'name': path.parent.name, 'status': read_text(path),
                           'modes': read_text(path.parent / 'modes').splitlines()[:32]})
    if not connectors:
        if Path(root) == DRM_ROOT and image_family() == 'jetson':
            svc = 'nv-load-display-modules.service'
            state = _service_state(svc)
            if state == 'failed':
                return result('fail',
                              f'No DRM connectors found; {svc} is failed',
                              details={'service': svc, 'service_state': state})
            return result('skip',
                          f'No DRM connectors found ({svc}: {state or "unknown"})',
                          details={'service': svc, 'service_state': state or 'unknown'})
        return result('skip', 'No DRM connectors found')
    return result('needs_review', f'{len(connectors)} display connector(s) found',
                  value=len(connectors), unit='connectors',
                  details={'connectors': connectors})


if __name__ == '__main__':
    print(json.dumps(probe(), ensure_ascii=False))
