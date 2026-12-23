#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0
# Copyright (C) 2026 wentywenty

"""Inspect PCIe devices and detect endpoints without a bound kernel driver."""

import json
from pathlib import Path
import shutil
import subprocess

from loader.plugin_helpers import read_text, result


PLUGIN = {
    'id': 'RP061',
    'station': ['robopi2', 'rdkx5', 'opi5pro', 'jetson'],
    'clients': ['tui', 'csharp'],
    'author': 'MsFANRUI',
    'name': 'PCIe devices and driver binding',
    'version': '1.0',
    'lifecycle': 'testing',
    'generic': True,
    'safety': 'passive',
    'category': 'system',
    'component': ['bsp'],
    'requires': ['pcie'],
    'timeout_s': 10,
    'documentation': {
        'title': 'PCIe 设备与驱动绑定',
        'criterion': '扫描 `/sys/bus/pci/devices`，所有非桥接 PCIe 终端设备均应成功绑定内核驱动。',
    },
}


PCI_ROOT = Path('/sys/bus/pci/devices')


def _lspci_descriptions():
    if not shutil.which('lspci'):
        return {}
    try:
        completed = subprocess.run(['lspci', '-D'], capture_output=True, text=True,
                                   timeout=5, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return {}
    if completed.returncode != 0:
        return {}
    mapping = {}
    for line in completed.stdout.splitlines():
        slot, _, desc = line.partition(' ')
        if slot and desc:
            mapping[slot.strip()] = desc.strip()
    return mapping


def _is_bridge(pci_class):
    # 0x06xxxx = Bridge device (PCI-to-PCI bridge, host bridge, etc.)
    return str(pci_class or '').lower().startswith('0x06')


def probe(root=PCI_ROOT):
    root = Path(root)
    if not root.is_dir():
        return result('skip', 'PCIe sysfs directory not found')
    descs = _lspci_descriptions() if root == PCI_ROOT else {}
    devices = []
    unbound = []
    for path in sorted(root.iterdir()):
        if not path.is_dir():
            continue
        pci_class = read_text(path / 'class')
        vendor = read_text(path / 'vendor').replace('0x', '')
        device = read_text(path / 'device').replace('0x', '')
        driver_link = path / 'driver'
        try:
            driver = driver_link.resolve().name if driver_link.exists() else ''
        except OSError:
            driver = ''
        entry = {
            'slot': path.name,
            'id': f'{vendor}:{device}' if vendor or device else '',
            'class': pci_class,
            'driver': driver or '(none)',
            'description': descs.get(path.name, ''),
        }
        devices.append(entry)
        if not driver and not _is_bridge(pci_class):
            unbound.append(entry)
    if not devices:
        return result('skip', 'No PCIe devices enumerated', value=0, unit='devices')
    details = {'devices': devices}
    if unbound:
        details['unbound_endpoints'] = unbound
        slots = ', '.join(d['slot'] for d in unbound[:5])
        return result('fail',
                      f'{len(unbound)} PCIe endpoint(s) without bound driver: {slots}',
                      value=len(unbound), unit='unbound', details=details)
    return result('pass',
                  f'{len(devices)} PCIe device(s) enumerated; all endpoints bound',
                  value=len(devices), unit='devices', details=details)


if __name__ == '__main__':
    print(json.dumps(probe(), ensure_ascii=False))
