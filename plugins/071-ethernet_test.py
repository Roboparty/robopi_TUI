#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0
# Copyright (C) 2026 wentywenty

"""Read wired Ethernet link state and optionally measure iperf3 throughput.

Without ``peer`` the test only inspects link mode with ethtool. With ``peer``
it also runs an iperf3 client for ``seconds`` against that host, which must be
running ``iperf3 -s``.
"""

import json
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path

from loader.plugin_helpers import plugin_params, result


PLUGIN = {
    'id': 'RP071',
    'station': ['robopi2', 'rdkx5', 'opi5pro', 'jetson', 'robopi5'],
    'clients': ['tui', 'csharp'],
    'author': 'wentywenty',
    'name': 'Wired Ethernet link and throughput',
    'version': '1.1',
    'lifecycle': 'testing',
    'kind': 'test',
    'generic': False,
    'safety': 'query',
    'category': 'network',
    'component': ['rpserver', 'bsp'],
    'requires': ['ethernet'],
    'depends_on': [],
    'timeout_s': 30,
    'inputs': [
        {'name': 'interface', 'label': '网口名（留空自动选择）', 'type': 'text',
         'required': False, 'pattern': '[A-Za-z0-9_.:-]{1,32}'},
        {'name': 'peer', 'label': 'iperf3 对端 IP（可选）', 'type': 'text',
         'required': False, 'pattern': '[A-Za-z0-9_.:-]{1,64}'},
        {'name': 'seconds', 'label': 'iperf3 时长（秒）', 'type': 'integer',
         'default': 5, 'minimum': 1, 'maximum': 20},
    ],
    'documentation': {
        'title': '有线网卡链路与吞吐',
        'criterion': 'ethtool 须报告链路已连接、有效速率和双工模式，信息不全时需复核；'
                     '提供 peer 时 iperf3 必须绑定所选网卡并返回正吞吐量。',
    },
}

NET = Path('/sys/class/net')


def params():
    if '--params' in sys.argv or '--params-stdin' in sys.argv:
        return plugin_params()
    return {}


def pick_interface(root=NET):
    for path in sorted(root.iterdir()):
        name = path.name
        if name == 'lo' or name.startswith(('can', 'wlan', 'wl', 'docker', 'veth', 'tun')):
            continue
        if (path / 'device').exists():
            return name
    return None


def link_info(interface):
    if shutil.which('ethtool') is None:
        return None
    try:
        process = subprocess.run(['ethtool', interface], capture_output=True, text=True,
                                 timeout=5, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None
    text = process.stdout or ''
    if process.returncode:
        return None
    info = {}
    for key in ('Speed', 'Duplex', 'Link detected'):
        match = re.search(rf'^[ \t]*{key}:[ \t]*(\S+)', text, re.M)
        if match:
            info[key.lower().replace(' ', '_')] = match.group(1)
    return info


def iperf(interface, peer, seconds):
    if shutil.which('iperf3') is None:
        return None, 'iperf3 is not installed'
    try:
        # Leave time for ethtool (5s) and the executor within the 30s query budget.
        process = subprocess.run(['iperf3', '--bind-dev', interface, '-c', peer, '-t', str(seconds), '-J'],
                                 capture_output=True, text=True, timeout=min(seconds + 15, 23),
                                 check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return None, str(exc)
    if process.returncode:
        reason = (process.stderr or process.stdout or '').strip()[:200]
        return None, f'iperf3 exited {process.returncode}: {reason}'
    try:
        data = json.loads(process.stdout or '{}')
    except ValueError:
        return None, 'iperf3 output is not JSON'
    if not isinstance(data, dict):
        return None, 'unexpected iperf3 report'
    if data.get('error'):
        return None, str(data['error'])[:200]
    end = data.get('end')
    if not isinstance(end, dict):
        return None, 'iperf3 reported no summary'
    summary = end.get('sum_received') or end.get('sum')
    bps = summary.get('bits_per_second') if isinstance(summary, dict) else None
    if type(bps) not in (int, float) or not math.isfinite(bps) or bps <= 0:
        return None, 'iperf3 reported no throughput'
    return float(bps) / 1e6, ''


def measure(interface='', peer='', seconds=5, root=NET):
    name = interface or pick_interface(root)
    if not name:
        return result('fail', 'no wired Ethernet interface found')
    if not re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_.:-]*', name) or not (root / name).is_dir():
        return result('fail', f'interface {name} does not exist')
    details = {'interface': name}
    info = link_info(name)
    if info is None:
        return result('needs_review', f'{name}: ethtool unavailable or failed', details=details)
    details.update(info)
    link = info.get('link_detected', '').lower()
    if link == 'no':
        return result('fail', f'{name}: link down', details=details)
    if link != 'yes':
        return result('needs_review', f'{name}: link status unknown', details=details)
    if (not re.fullmatch(r'[1-9]\d*(?:\.\d+)?[KMGT]?b/s', info.get('speed', ''), re.I)
            or info.get('duplex', '').lower() not in ('full', 'half')):
        return result('needs_review', f'{name}: missing or invalid Speed/Duplex', details=details)
    message = f'{name}: link {info["speed"]} {info["duplex"]} duplex'
    if peer:
        mbps, error = iperf(name, peer, seconds)
        details['iperf3'] = {'peer': peer, 'seconds': seconds}
        if error:
            details['iperf3']['error'] = error
            return result('needs_review' if 'not installed' in error else 'fail',
                          f'{name}: link ok, iperf3 failed: {error}', details=details)
        details['iperf3']['mbps'] = round(mbps, 1)
        return result('pass', f'{message}, iperf3 {mbps:.1f} Mb/s',
                      value=round(mbps, 1), unit='Mbit/s',
                      details=details)
    return result('pass', message, details=details)


if __name__ == '__main__':
    print(json.dumps(measure(**params()), ensure_ascii=False))
