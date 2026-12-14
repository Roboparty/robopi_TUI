#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0
# Copyright (C) 2026 wentywenty

"""Read-only Wi-Fi interface, driver, rfkill, and visible AP diagnostics."""

import json
from pathlib import Path
import shutil
import subprocess

from loader.plugin_helpers import read_text, result


PLUGIN = {
    'id': 'RP064',
    'station': ['robopi2', 'rdkx5', 'opi5pro', 'jetson'],
    'clients': ['tui', 'csharp'],
    'author': 'MsFANRUI',
    'name': 'Wi-Fi read-only diagnostics',
    'version': '1.0',
    'lifecycle': 'testing',
    'generic': True,
    'safety': 'passive',
    'category': 'network',
    'component': ['rpserver', 'bsp'],
    'requires': [],
    'timeout_s': 15,
    'documentation': {
        'title': 'Wi-Fi 只读诊断',
        'criterion': '检查无线网卡接口、驱动加载、rfkill 软硬开关状态及周边可见 AP 列表。',
    },
}


NET_ROOT = Path('/sys/class/net')
RFKILL_ROOT = Path('/sys/class/rfkill')


def _rfkill_wifi(root=RFKILL_ROOT):
    entries = []
    for path in sorted(Path(root).glob('rfkill*')) if Path(root).is_dir() else []:
        if read_text(path / 'type') != 'wlan':
            continue
        entries.append({
            'name': read_text(path / 'name'),
            'soft_blocked': read_text(path / 'soft') == '1',
            'hard_blocked': read_text(path / 'hard') == '1',
        })
    return entries


def _visible_aps():
    if not shutil.which('nmcli'):
        return []
    try:
        completed = subprocess.run(
            ['nmcli', '-t', '-f', 'SSID,SIGNAL,SECURITY,ACTIVE', 'dev', 'wifi', 'list', '--rescan', 'no'],
            capture_output=True, text=True, timeout=8, check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return []
    if completed.returncode != 0:
        return []
    aps = []
    seen = set()
    for line in completed.stdout.splitlines():
        parts = line.split(':')
        if len(parts) < 4:
            continue
        ssid = parts[0] or '(hidden)'
        key = (ssid, parts[2])
        if key in seen:
            continue
        seen.add(key)
        aps.append({
            'ssid': ssid,
            'signal': parts[1],
            'security': parts[2] or 'open',
            'active': parts[3],
        })
        if len(aps) >= 10:
            break
    return aps


def probe(net_root=NET_ROOT, rfkill_root=RFKILL_ROOT):
    ifaces = []
    for path in sorted(Path(net_root).iterdir()) if Path(net_root).is_dir() else []:
        if not (path / 'wireless').is_dir():
            continue
        driver_link = path / 'device' / 'driver'
        try:
            driver = driver_link.resolve().name if driver_link.exists() else ''
        except OSError:
            driver = ''
        ifaces.append({
            'name': path.name,
            'driver': driver or '(unknown)',
            'operstate': read_text(path / 'operstate'),
            'address': read_text(path / 'address'),
        })
    rfkill = _rfkill_wifi(rfkill_root)
    if not ifaces:
        return result('skip', 'No wireless network interface found',
                      details={'rfkill': rfkill})
    aps = _visible_aps() if Path(net_root) == NET_ROOT else []
    details = {'interfaces': ifaces, 'rfkill': rfkill}
    if aps:
        details['visible_aps'] = aps
    if any(r['hard_blocked'] for r in rfkill):
        return result('fail', 'Wi-Fi is hard-blocked by rfkill',
                      value=len(ifaces), unit='ifaces', details=details)
    if any(r['soft_blocked'] for r in rfkill):
        return result('needs_review', 'Wi-Fi is soft-blocked by rfkill',
                      value=len(ifaces), unit='ifaces', details=details)
    summary = f"{len(ifaces)} Wi-Fi interface(s) ready ({ifaces[0]['name']}/{ifaces[0]['driver']})"
    if aps:
        summary += f', {len(aps)} AP(s) visible'
    return result('pass', summary, value=len(aps) if aps else len(ifaces),
                  unit='aps' if aps else 'ifaces', details=details)


if __name__ == '__main__':
    print(json.dumps(probe(), ensure_ascii=False))
