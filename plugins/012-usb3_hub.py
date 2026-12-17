#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0
# Copyright (C) 2026 wentywenty

"""Require an external SuperSpeed USB hub to be enumerated."""

import json
from pathlib import Path

from loader.plugin_helpers import read_text, result


PLUGIN = {
    'id': 'RP012',
    'station': ['robopi2', 'rdkx5', 'opi5pro', 'jetson', 'robopi5'],
    'clients': ['tui', 'csharp'],
    'author': 'wentywenty',
    'name': 'USB 3.0 expansion hub',
    'version': '1.1',
    'lifecycle': 'testing',
    'safety': 'passive',
    'category': 'usb',
    'component': ['bsp'],
    'requires': ['usb'],
    'timeout_s': 5,
    'documentation': {
        'title': 'USB 3.0 扩展坞与 SuperSpeed 外设',
        'criterion': '外部 Hub（设备类/接口类 `09`）速率至少 5000 Mb/s；同时记录所有握手 SuperSpeed (≥5000 Mb/s) 的外部 USB 外设。',
    },
}


USB_ROOT = Path('/sys/bus/usb/devices')


def probe(root=USB_ROOT):
    hubs = []
    superspeed_devices = []
    for vendor_file in sorted(root.glob('*/idVendor')):
        directory = vendor_file.parent
        if '-' not in directory.name:
            continue
        try:
            speed = float(read_text(directory / 'speed'))
        except ValueError:
            continue
        if speed < 5000:
            continue
        try:
            device_class = int(read_text(directory / 'bDeviceClass'), 16)
        except ValueError:
            device_class = -1
        interface_classes = [read_text(path) for path in
                             root.glob(directory.name + ':*/bInterfaceClass')]
        is_hub = device_class == 9 or '09' in interface_classes
        entry = {'device': directory.name, 'vendor_id': read_text(vendor_file),
                 'product_id': read_text(directory / 'idProduct'),
                 'name': read_text(directory / 'product'),
                 'speed_mbps': read_text(directory / 'speed'),
                 'usb_version': read_text(directory / 'version'),
                 'device_version': read_text(directory / 'bcdDevice')}
        if is_hub:
            hubs.append(entry)
        else:
            superspeed_devices.append(entry)
    details = {'hubs': hubs}
    if superspeed_devices:
        details['superspeed_devices'] = superspeed_devices
    if hubs:
        msg = f'{len(hubs)} external SuperSpeed USB hub(s) enumerated'
        if superspeed_devices:
            msg += f' (+ {len(superspeed_devices)} SuperSpeed device(s))'
        return result('pass', msg, value=len(hubs), unit='hubs', details=details)
    if superspeed_devices:
        return result('needs_review',
                      f'0 external SuperSpeed hubs, {len(superspeed_devices)} SuperSpeed device(s) enumerated',
                      value=len(superspeed_devices), unit='devices', details=details)
    return result('fail', '0 external SuperSpeed USB hub(s) enumerated',
                  value=0, unit='hubs', details=details)


if __name__ == '__main__':
    print(json.dumps(probe(), ensure_ascii=False))
