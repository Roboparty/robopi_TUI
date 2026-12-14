#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0
# Copyright (C) 2026 wentywenty

"""Read-only hardware and operating system resource snapshot."""

import json
import os
from pathlib import Path
import platform
import shutil

from loader import deb_assets
from loader.board_context import board_id, board_model, image_family
from loader.plugin_helpers import result


PLUGIN = {
    'id': 'RP067',
    'station': ['robopi2', 'rdkx5', 'opi5pro', 'jetson'],
    'clients': ['tui', 'csharp'],
    'author': 'MsFANRUI',
    'name': 'System resource snapshot',
    'version': '1.1',
    'lifecycle': 'testing',
    'generic': True,
    'safety': 'passive',
    'category': 'system',
    'component': ['bsp'],
    'requires': [],
    'timeout_s': 5,
    'documentation': {
        'title': '系统基础资源快照',
        'criterion': '采集平台、设备树型号、内核、OS、CPU、内存、根分区，以及 deb 安装的 RoboParty 包版本、服务状态和关键文件（setup.bash、start_robot.sh、rp_server 模块等）。',
    },
}


def _os_pretty_name(path=Path('/etc/os-release')):
    try:
        for line in Path(path).read_text(encoding='utf-8', errors='replace').splitlines():
            if line.startswith('PRETTY_NAME='):
                return line.split('=', 1)[1].strip().strip('"\'')
    except OSError:
        pass
    return ''


def _meminfo_mb(path=Path('/proc/meminfo')):
    values = {}
    try:
        for line in Path(path).read_text(encoding='utf-8', errors='replace').splitlines():
            key, _, rest = line.partition(':')
            if key in ('MemTotal', 'MemAvailable'):
                parts = rest.strip().split()
                if parts:
                    values[key] = round(int(parts[0]) / 1024)
    except (OSError, ValueError):
        pass
    return values.get('MemTotal'), values.get('MemAvailable')


def probe():
    bid, source = board_id()
    family = image_family()
    model = board_model()
    mem_total, mem_avail = _meminfo_mb()
    disk = shutil.disk_usage('/')
    disk_total_gb = round(disk.total / (1024 ** 3), 1)
    disk_free_gb = round(disk.free / (1024 ** 3), 1)
    details = {
        'board': bid or 'unknown',
        'board_source': source,
        'image_family': family,
        'model': model or '(unavailable)',
        'os': _os_pretty_name() or platform.platform(),
        'kernel': platform.release(),
        'arch': platform.machine(),
        'cpu_cores': os.cpu_count() or 0,
        'memory_total_mb': mem_total,
        'memory_available_mb': mem_avail,
        'root_disk_total_gb': disk_total_gb,
        'root_disk_free_gb': disk_free_gb,
        'roboparty_packages': deb_assets.packages(),
        'roboparty_units': deb_assets.unit_states(),
        'roboparty_files': deb_assets.key_paths(),
    }
    summary = (f"{bid or 'unknown'} ({family}) | {platform.release()} | "
               f"{os.cpu_count() or 0} cores | {mem_avail}/{mem_total} MB RAM | "
               f"{disk_free_gb}/{disk_total_gb} GB free")
    return result('pass', summary, value=mem_total, unit='MB', details=details)


if __name__ == '__main__':
    print(json.dumps(probe(), ensure_ascii=False))
