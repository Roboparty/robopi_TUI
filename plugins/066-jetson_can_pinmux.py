#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0
# Copyright (C) 2026 wentywenty

"""Read-only verification of Jetson CAN pinmux configuration (no CAN frames sent)."""

import json
from pathlib import Path
import re

from loader.board_context import can_interfaces
from loader.plugin_helpers import result


PLUGIN = {
    'id': 'RP066',
    'station': ['jetson'],
    'clients': ['tui', 'csharp'],
    'author': 'MsFANRUI',
    'name': 'Jetson CAN pinmux check',
    'version': '1.0',
    'lifecycle': 'testing',
    'safety': 'passive',
    'category': 'interfaces',
    'component': ['dts', 'motor'],
    'requires': ['jetson'],
    'timeout_s': 5,
    'documentation': {
        'title': 'Jetson CAN 引脚复用只读核查',
        'criterion': '只读检查 `/sys/kernel/debug/pinctrl/*/pinmux-pins` 中 can0/can1 引脚复用功能，不发送任何 CAN 帧、不修改波特率。',
    },
}


PINCTRL_ROOT = Path('/sys/kernel/debug/pinctrl')


def parse_can_pinconf_groups(text):
    pins = []
    current = None
    for raw_line in (text or '').splitlines():
        header = re.match(r'^\d+\s+\(([^)]+)\):', raw_line.strip())
        if header:
            if current is not None:
                pins.append(current)
                current = None
            name = header.group(1).strip()
            lower = name.lower()
            if re.match(r'^can[01]_(dout|din)(_|$)', lower):
                expected = 'can0' if lower.startswith('can0_') else 'can1'
                current = {
                    'pin': name,
                    'expected': expected,
                    'function': '',
                    'tristate': '',
                    'enable_input': '',
                    'ok': False,
                }
            continue
        if current is not None:
            stripped = raw_line.strip()
            if stripped.startswith('function='):
                fn = stripped.split('=', 1)[1].strip()
                current['function'] = fn
                current['ok'] = fn.lower() == current['expected']
            elif stripped.startswith('tristate='):
                current['tristate'] = stripped.split('=', 1)[1].strip()
            elif stripped.startswith('enable-input='):
                current['enable_input'] = stripped.split('=', 1)[1].strip()
    if current is not None:
        pins.append(current)
    return pins


def probe(pinctrl_root=PINCTRL_ROOT):
    pinctrl_root = Path(pinctrl_root)
    if not pinctrl_root.is_dir():
        return result('skip', 'Debugfs pinctrl directory not accessible (requires root)')
    group_files = sorted(pinctrl_root.glob('*/pinconf-groups'))
    if not group_files:
        return result('skip', 'No pinconf-groups files found under debugfs')
    pins = []
    for path in group_files:
        try:
            pins.extend(parse_can_pinconf_groups(path.read_text(encoding='utf-8', errors='replace')))
        except OSError:
            continue
    if not pins:
        return result('skip', 'No CAN pins found in pinctrl pinconf-groups')
    bad = [p for p in pins if not p['ok']]
    ifaces = can_interfaces()
    details = {'can_interfaces': ifaces, 'pins': pins}
    if bad:
        bad_desc = ', '.join(f"{p['pin']}={p['function']}" for p in bad)
        return result('fail',
                      f'{len(bad)}/{len(pins)} CAN pin(s) not muxed to CAN: {bad_desc}',
                      value=len(bad), unit='misconfigured', details=details)
    return result('pass',
                  f'All {len(pins)} CAN pin(s) properly muxed ({", ".join(ifaces) or "no netdev"})',
                  value=len(pins), unit='pins', details=details)


if __name__ == '__main__':
    print(json.dumps(probe(), ensure_ascii=False))
