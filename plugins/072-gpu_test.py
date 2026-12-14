#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0
# Copyright (C) 2026 wentywenty

"""Inspect the GPU device and renderer (read-only).

NVIDIA boards are probed with nvidia-smi; the other SoCs use es2_info or
glxinfo. Only DRM nodes and version strings are read, nothing is rendered to
the panel.
"""

import json
import re
import shutil
import subprocess
from pathlib import Path

from loader.plugin_helpers import result


PLUGIN = {
    'id': 'RP072',
    'station': ['robopi2', 'rdkx5', 'opi5pro', 'jetson', 'robopi5'],
    'clients': ['tui', 'csharp'],
    'author': 'wentywenty',
    'name': 'GPU device and renderer',
    'version': '1.0',
    'lifecycle': 'testing',
    'kind': 'test',
    'generic': False,
    'safety': 'query',
    'category': 'ai',
    'component': ['inference'],
    'requires': ['gpu'],
    'depends_on': [],
    'timeout_s': 30,
    'documentation': {
        'title': 'GPU 设备与渲染器',
        'criterion': '列出 DRM 节点并读到驱动/渲染器；NVIDIA 用 nvidia-smi，'
                     '其它 SoC 用 es2_info 或 glxinfo。设备存在但读不到渲染器为 needs_review。',
    },
}

DRM = Path('/sys/class/drm')
DEV_DRM = Path('/dev/dri')


def run(command, timeout=8):
    try:
        return subprocess.run(command, capture_output=True, text=True, timeout=timeout,
                              check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None


def text_file(path):
    try:
        return path.read_text(errors='replace').strip()
    except OSError:
        return None


def drm_devices(root=DRM, dev=DEV_DRM):
    devices = []
    for card in sorted(root.glob('card*')):
        if not re.fullmatch(r'card[0-9]+', card.name):
            continue
        device = card / 'device'
        driver = device / 'driver'
        devices.append({
            'card': card.name,
            'vendor': text_file(device / 'vendor'),
            'device': text_file(device / 'device'),
            'driver': driver.resolve().name if driver.exists() else None,
        })
    return {'cards': devices,
            'nodes': sorted(path.name for path in dev.glob('*')) if dev.is_dir() else []}


def nvidia():
    if shutil.which('nvidia-smi') is None:
        return None
    process = run(['nvidia-smi', '--query-gpu=name,driver_version,memory.total',
                   '--format=csv,noheader'], 10)
    if process is None or process.returncode:
        return None
    lines = [line for line in (process.stdout or '').splitlines() if line.strip()]
    if not lines:
        return None
    return {'renderer': lines[0].split(',')[0].strip(), 'smi': lines}


def renderer():
    for command, keys in ((['es2_info'], ('GL_RENDERER', 'GL_VERSION')),
                          (['glxinfo', '-B'], ('OpenGL renderer string', 'OpenGL version string'))):
        if shutil.which(command[0]) is None:
            continue
        process = run(command, 8)
        if process is None or process.returncode:
            continue
        text = process.stdout or ''
        found = {}
        for line in text.splitlines():
            for key in keys:
                if line.strip().startswith(key):
                    found[key] = line.split(':', 1)[-1].strip()
        if found:
            return {'tool': command[0], **found}
    return None


def probe(drm_root=DRM, dev_root=DEV_DRM):
    info = drm_devices(drm_root, dev_root)
    has_device = bool(info['cards'] or info['nodes'] or any(Path('/dev').glob('nvidia*')))
    details = {'drm': info}
    if not has_device:
        return result('fail', 'no GPU/DRM device found', details=details)
    smi = nvidia()
    if smi:
        details['nvidia_smi'] = smi['smi']
        return result('pass', f"GPU {smi['renderer']}", details=details)
    gl = renderer()
    if gl:
        details['renderer'] = gl
        return result('pass', f"GPU renderer {gl.get('GL_RENDERER') or gl.get('OpenGL renderer string')}",
                      details=details)
    return result('needs_review', 'GPU device present but no renderer query tool',
                  details=details)


if __name__ == '__main__':
    print(json.dumps(probe(), ensure_ascii=False))
