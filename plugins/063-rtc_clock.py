#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0
# Copyright (C) 2026 wentywenty

"""Check hardware RTC presence, driver name, and power-loss time retention."""

import json
from pathlib import Path
import re
import subprocess
import time

from loader.plugin_helpers import read_text, result


PLUGIN = {
    'id': 'RP063',
    'station': ['robopi2', 'rdkx5', 'opi5pro', 'jetson'],
    'clients': ['tui', 'csharp'],
    'author': 'MsFANRUI',
    'name': 'RTC clock and battery retention',
    'version': '1.1',
    'lifecycle': 'testing',
    'generic': True,
    'safety': 'passive',
    'category': 'system',
    'component': ['bsp'],
    'requires': ['rtc'],
    'timeout_s': 5,
    'documentation': {
        'title': 'RTC 实时时钟与掉电保持',
        'criterion': '读取 `/sys/class/rtc/rtc0` 与开机 `dmesg` 的 `hctosys` 记录，确认当前及开机时的 RTC 年份均 >= 2024（未回退到 1970，防止被联网 NTP 回写掩盖）且与系统时间偏差在 300 秒以内。',
    },
}


RTC_ROOT = Path('/sys/class/rtc')
MIN_VALID_YEAR = 2024
MAX_DRIFT_S = 300
HCTOSYS_RE = re.compile(
    r'setting system clock to (\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}[^(\n]*)\((\d+)\)'
)


def _read_dmesg():
    try:
        completed = subprocess.run(['dmesg'], capture_output=True, text=True, timeout=3, check=False)
        if completed.returncode == 0:
            return completed.stdout
    except (OSError, subprocess.TimeoutExpired):
        pass
    return None


def _parse_boot_rtc(dmesg_text):
    if not dmesg_text:
        return None
    matches = HCTOSYS_RE.findall(dmesg_text)
    if not matches:
        return None
    time_str, epoch_str = matches[-1]
    time_str = time_str.strip()
    try:
        year = int(time_str.split('-', 1)[0])
        epoch = int(epoch_str)
    except (ValueError, IndexError):
        return None
    return {'boot_rtc_time': time_str, 'boot_rtc_year': year, 'boot_rtc_epoch': epoch}


def _list_rtc_devices(root):
    devices = []
    if not Path(root).is_dir():
        return devices
    for entry in sorted(Path(root).glob('rtc*')):
        if not entry.is_dir():
            continue
        devices.append({
            'device': entry.name,
            'driver': read_text(entry / 'name'),
            'hctosys': read_text(entry / 'hctosys'),
        })
    return devices


def probe(root=RTC_ROOT, now_epoch=None, dmesg_text=None):
    rtc0 = Path(root) / 'rtc0'
    if not rtc0.is_dir():
        return result('skip', 'No /sys/class/rtc/rtc0 device found')
    name = read_text(rtc0 / 'name')
    date_str = read_text(rtc0 / 'date')
    time_str = read_text(rtc0 / 'time')
    epoch_str = read_text(rtc0 / 'since_epoch')
    sys_epoch = int(time.time()) if now_epoch is None else int(now_epoch)

    try:
        year = int(date_str.split('-', 1)[0])
    except (ValueError, IndexError):
        year = 0
    try:
        rtc_epoch = int(epoch_str)
        drift = abs(rtc_epoch - sys_epoch)
    except ValueError:
        rtc_epoch = None
        drift = None

    if dmesg_text is None:
        dmesg_text = _read_dmesg()
    boot_rtc = _parse_boot_rtc(dmesg_text)
    rtc_devices = _list_rtc_devices(root)
    tegra_internal_only = (
        'tegra_rtc' in name
        and not any('nvvrs' in dev['driver'] for dev in rtc_devices)
    )

    details = {
        'device': 'rtc0',
        'driver': name,
        'rtc_datetime_utc': f'{date_str} {time_str}'.strip(),
        'rtc_epoch': rtc_epoch,
        'system_epoch': sys_epoch,
        'drift_s': drift,
        'boot_rtc': boot_rtc,
        'rtc_devices': rtc_devices,
        'tegra_internal_rtc_only': tegra_internal_only,
    }
    if year < MIN_VALID_YEAR:
        return result('fail',
                      f'RTC time invalid ({date_str} {time_str}); battery may be missing or drained',
                      value=drift, unit='s', details=details)
    if boot_rtc is not None and boot_rtc['boot_rtc_year'] < MIN_VALID_YEAR:
        hint = ' (only tegra_rtc registered, PMIC nvvrs-pseq-rtc missing)' if tegra_internal_only else ''
        return result(
            'fail',
            f"RTC boot time reset to {boot_rtc['boot_rtc_time']} "
            f"(current {date_str} {time_str} UTC likely synced by NTP){hint}",
            value=drift, unit='s', details=details,
        )
    if drift is not None and drift > MAX_DRIFT_S:
        return result('needs_review',
                      f'RTC {date_str} {time_str} UTC differs from system clock by {drift}s',
                      value=drift, unit='s', details=details)
    return result('pass',
                  f'RTC ({name}) valid: {date_str} {time_str} UTC (drift {drift}s)',
                  value=drift, unit='s', details=details)


if __name__ == '__main__':
    print(json.dumps(probe(), ensure_ascii=False))
