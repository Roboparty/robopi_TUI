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
    'name': 'GPU device and renderer identification (no compute test)',
    'version': '1.1',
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
        'title': 'GPU 设备与渲染器识别（不测算力）',
        'criterion': '识别设备并通过 nvidia-smi 读取 GPU 名称，或由 es2_info/glxinfo 读取渲染器名称。'
                     '仅有版本号、已知软件渲染、工具缺失或查询失败均需复核。',
    },
}

DRM = Path('/sys/class/drm')
DEV_DRM = Path('/dev/dri')


def query(command, issues, timeout=8):
    tool = command[0]
    if not shutil.which(tool):
        issues[tool] = 'not installed'
        return None
    try:
        process = subprocess.run(command, capture_output=True, text=True, timeout=timeout,
                                 errors='replace', check=False)
    except subprocess.TimeoutExpired:
        issues[tool] = f'timed out after {timeout}s'
        return None
    except OSError as exc:
        issues[tool] = str(exc)
        return None
    if process.returncode:
        reason = (process.stderr or process.stdout or '').strip()[:160]
        issues[tool] = f'exit {process.returncode}: {reason}'
        return None
    return process.stdout or ''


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


def valid_name(name):
    return name.lower() not in ('', 'none', '(null)', 'unknown', 'n/a', '[n/a]', '[not supported]')


def renderer(issues):
    for command, keys in ((['es2_info'], ('GL_RENDERER', 'GL_VERSION')),
                          (['glxinfo', '-B'], ('OpenGL renderer string', 'OpenGL version string'))):
        tool = command[0]
        text = query(command, issues)
        if text is None:
            continue
        found = {}
        for line in text.splitlines():
            key, sep, value = line.partition(':')
            if sep and key.strip() in keys:
                found[key.strip()] = value.strip()
        name = found.get(keys[0], '')
        if not valid_name(name):
            issues[tool] = 'renderer name missing'
            continue
        if re.search(r'llvmpipe|softpipe|swrast|swiftshader|software rasterizer|lavapipe', name, re.I):
            issues[tool] = f'software renderer: {name}'
            return None
        return {'tool': tool, **found}
    return None


def probe(drm_root=DRM, dev_root=DEV_DRM):
    info = drm_devices(drm_root, dev_root)
    has_device = (info['cards'] or any(re.fullmatch(r'(card|renderD)\d+', n) for n in info['nodes'])
                  or any(Path('/dev').glob('nvidia*')))
    details = {'drm': info}
    if not has_device:
        return result('fail', 'no GPU/DRM device found', details=details)
    issues = {}
    if shutil.which('nvidia-smi'):
        text = query(['nvidia-smi', '--query-gpu=name,driver_version,memory.total',
                      '--format=csv,noheader'], issues, 10)
        if text is not None:
            lines = [line for line in text.splitlines() if line.strip()]
            for line in lines:
                name, sep, _ = line.partition(',')
                if sep and valid_name(name.strip()):
                    details['nvidia_smi'] = lines
                    return result('pass', f'GPU {name.strip()}', details=details)
            issues['nvidia-smi'] = 'GPU name missing'
    gl = renderer(issues)
    if gl:
        details['renderer'] = gl
        return result('pass', f"GPU renderer {gl.get('GL_RENDERER') or gl.get('OpenGL renderer string')}",
                      details=details)
    details['queries'] = issues
    if all(reason == 'not installed' for reason in issues.values()):
        message = 'GPU present; es2_info and glxinfo not installed'
    else:
        message = 'GPU present; ' + '; '.join(f'{tool}: {reason}' for tool, reason in issues.items()
                                             if reason != 'not installed')
    return result('needs_review', message, details=details)


if __name__ == '__main__':
    print(json.dumps(probe(), ensure_ascii=False))
