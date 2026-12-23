#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0
# Copyright (C) 2026 wentywenty

"""Exercise RoboPi2 HPM reset and verify USB / SocketCAN recovery."""

from collections import Counter
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import time
import uuid

from loader import board_snapshot
from loader.board_backend import check_can, usb_ready
from loader.plugin_helpers import plugin_params, result


PLUGIN = {
    'id': 'RP014',
    'station': ['robopi2'],
    'clients': ['tui'],
    'author': 'wentywenty',
    'name': 'HPM reset and USB recovery stress',
    'version': '2.0',
    'lifecycle': 'testing',
    'safety': 'active',
    'category': 'motor',
    'component': ['motor', 'bsp'],
    'batch': False,
    'confirm': 'Reset the HPM MCU on GPIO4_B5 for the selected cycles? HPM USB and can0-can3 will disconnect. Stop motor control first. The HPM reset monitor will be paused and restored.',
    'inputs': [
        {'name': 'cycles', 'label': '复位次数', 'type': 'integer',
         'minimum': 1, 'maximum': 100, 'default': 100, 'required': True},
    ],
    'requires': ['usb'],
    'capabilities': ['hpm'],
    'depends_on': ['RP013'],
    'timeout_s': 3600,
    'documentation': {
        'title': 'HPM 复位与 USB 恢复压力测试',
        'criterion': '仅 RoboPi2；默认 100 次 GPIO4_B5 低电平复位、高电平释放，每轮 HPM 必须断开并恢复原 USB 身份及 gs_usb 的 can0-can3 UP，无新增内核严重错误；不验证 CAN 收发或电机通信。',
    },
}


HPM_RESET = Path('/sys/class/leds/hpm_reset/brightness')
BOOT_ENABLE = Path('/sys/class/leds/hpm_boot_enable/brightness')
REPORT_ROOT = Path('/var/lib/robopi-tui/reports/hpm-reset-stress')
MONITOR = 'hpm-sreset.service'
KERNEL_ERRORS = re.compile(r'oops|panic|call trace|bug:', re.IGNORECASE)


class TestInterrupted(Exception):
    pass


def stop_on_signal(signum, frame):
    raise TestInterrupted(f'Signal {signum} interrupted HPM stress test')


def deployment_lock():
    from loader.task_runtime import control_lock
    return control_lock()


def preflight(reset_path=HPM_RESET, boot_path=BOOT_ENABLE,
              model_path=Path('/proc/device-tree/model')):
    if 'robopi2' not in model_path.read_text().lower():
        raise ValueError('HPM reset stress supports the RoboPi2 hpm_reset mapping only')
    if not os.access(reset_path, os.W_OK):
        raise ValueError(f'HPM reset is not writable: {reset_path}')
    if (reset_path.parent / 'max_brightness').read_text().strip() != '1':
        raise ValueError('HPM reset must be a binary GPIO LED')
    if '[none]' not in (reset_path.parent / 'trigger').read_text():
        raise ValueError('HPM reset has an active LED trigger')
    if reset_path.read_text().strip() != '1':
        raise ValueError('HPM reset is already asserted; expected idle brightness=1')
    if boot_path.read_text().strip() != '0':
        raise ValueError('HPM boot enable must be 0 (normal firmware mode)')


def collect():
    try:
        kernel = subprocess.run(['dmesg'], capture_output=True, text=True,
                                timeout=4, check=True).stdout
        return dict(usb=board_snapshot.usb(), can=board_snapshot.can(),
                    lsusb=board_snapshot.checked(['lsusb']),
                    dmesg=kernel)
    finally:
        board_snapshot.COMMANDS.clear()


def identity(device):
    return tuple(device.get(key, '') for key in ('vid', 'pid', 'path', 'serial'))


def recovery_issue(state, target=None):
    if not usb_ready(state['usb']):
        return 'Expected exactly one normal HPM USB device (1209:2323), without boot USB'
    recognition = check_can(state['usb'], state['can'])
    if recognition['outcome'] != 'pass':
        return recognition['message']
    device = recognition['usb']
    if not device.get('serial'):
        return 'HPM USB serial is missing; cannot verify device identity'
    if target is not None and identity(device) != identity(target):
        return 'HPM USB serial or physical port differs from the baseline'
    for name in ('can0', 'can1', 'can2', 'can3'):
        link = next(item for item in state['can'] if item['ifname'] == name)
        if 'UP' not in link.get('flags', []):
            return f'{name} has not recovered to UP'
    return ''


def new_kernel_errors(before, after):
    def errors(value):
        return Counter(line for line in value.splitlines() if KERNEL_ERRORS.search(line))
    return list((errors(after) - errors(before)).elements())


def wait_recovery(target, sample, pause, monotonic, timeout):
    deadline = monotonic() + timeout
    stable = 0
    state = {}
    while True:
        try:
            state = sample()
            issue = recovery_issue(state, target)
        except FileNotFoundError as exc:
            # sysfs entries can disappear between enumeration and attribute reads.
            state = {'sampling_error': str(exc)}
            issue = 'USB / CAN sysfs is still changing'
        stable = 0 if issue else stable + 1
        if stable >= 2:
            return state, ''
        remaining = deadline - monotonic()
        if remaining <= 0:
            return state, issue or 'HPM recovery did not remain stable for two samples'
        pause(min(0.5, remaining))


def save_snapshot(directory, state):
    directory.mkdir(mode=0o700)
    (directory / 'snapshot.json').write_text(
        json.dumps(state, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    for key in ('lsusb', 'dmesg'):
        (directory / f'{key}.txt').write_text(state.get(key, ''), encoding='utf-8')


def timestamp():
    return datetime.now(timezone.utc).isoformat()


def service_command(action, run):
    completed = run(['systemctl', action, MONITOR], capture_output=True, text=True,
                    timeout=2)
    if completed.returncode:
        raise RuntimeError(f'{MONITOR} {action}: {completed.stderr or completed.stdout}')


def monitor_active(run):
    completed = run(['systemctl', 'show', MONITOR, '-p', 'LoadState', '-p', 'ActiveState'],
                    capture_output=True, text=True, timeout=2)
    properties = dict(line.split('=', 1) for line in completed.stdout.splitlines() if '=' in line)
    if properties.get('LoadState') == 'not-found':
        return False
    if completed.returncode or properties.get('LoadState') != 'loaded':
        raise RuntimeError(f'Cannot inspect {MONITOR}: {completed.stderr or completed.stdout}')
    state = properties.get('ActiveState')
    if state not in ('active', 'inactive', 'failed'):
        raise RuntimeError(f'{MONITOR} is transitioning ({state}); retry after it settles')
    return state == 'active'


def probe(reset_path=HPM_RESET, report_root=REPORT_ROOT, sample=collect,
          pause=time.sleep, is_root=None, cycles=100, write_reset=None,
          snapshot=save_snapshot, check=None, present=None, lock=deployment_lock,
          run=subprocess.run, monotonic=time.monotonic, recovery_timeout=15):
    details = dict(passed_cycles=0, failed_cycles=0, requested_cycles=cycles,
                   log_directory=None, phase='preflight', reset_path=str(reset_path),
                   reset_assert=0, reset_release=1, monitor=MONITOR)
    directory = None
    restore_errors = []
    old_handlers = {}
    reset = write_reset or (lambda value: reset_path.write_text(str(value), encoding='ascii'))
    present = present or (lambda target: Path(target['path']).exists())
    check = check or (lambda: preflight(reset_path))
    try:
        if type(cycles) is not int or not 1 <= cycles <= 100:
            raise ValueError('cycles must be an integer from 1 to 100')
        if not (os.geteuid() == 0 if is_root is None else is_root()):
            raise ValueError('HPM reset stress test requires root')
        old_handlers = {number: signal.getsignal(number) for number in
                        (signal.SIGINT, signal.SIGTERM)}
        for number in old_handlers:
            signal.signal(number, stop_on_signal)
        with lock():
            check()
            report_root.mkdir(mode=0o700, parents=True, exist_ok=True)
            if report_root.is_symlink() or (os.name == 'posix' and report_root.stat().st_mode & 0o077):
                raise ValueError(f'HPM stress log directory is not private: {report_root}')
            directory = report_root / (datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')
                                       + '_' + uuid.uuid4().hex[:8])
            directory.mkdir(mode=0o700)
            details['log_directory'] = str(directory)
            reset_attempted = restart_monitor = False
            try:
                details['phase'] = 'pause_monitor'
                restart_monitor = monitor_active(run)
                details['monitor_was_active'] = restart_monitor
                if restart_monitor:
                    service_command('stop', run)
                check()
                details['phase'] = 'baseline'
                before = sample()
                issue = recovery_issue(before)
                if issue:
                    raise ValueError(f'HPM baseline is not ready: {issue}')
                target = check_can(before['usb'], before['can'])['usb']
                details['target'] = target
                snapshot(directory / 'initial', before)
                with (directory / 'result.log').open('w', encoding='utf-8') as log:
                    for cycle in range(1, cycles + 1):
                        details.update(phase='assert_reset', current_cycle=cycle)
                        reset_attempted = True
                        reset(0)
                        pause(2)
                        disconnected = not present(target)
                        details['phase'] = 'release_reset'
                        reset(1)
                        details['phase'] = 'wait_recovery'
                        after, issue = wait_recovery(target, sample, pause, monotonic,
                                                     recovery_timeout)
                        errors = new_kernel_errors(before['dmesg'], after.get('dmesg', ''))
                        issues = ([issue] if issue else [])
                        if not disconnected:
                            issues.append('HPM USB did not disconnect while reset was asserted')
                        if errors:
                            issues.append('New kernel errors: ' + '; '.join(errors))
                        stable = not issues
                        details['passed_cycles' if stable else 'failed_cycles'] += 1
                        verdict = 'PASS' if stable else 'FAIL'
                        line = (f'[{timestamp()}] [{cycle:03}] {verdict} '
                                f'disconnected={disconnected} ' + '; '.join(issues))
                        log.write(line + '\n')
                        log.flush()
                        os.fsync(log.fileno())
                        print(line, file=sys.stderr, flush=True)
                        if not stable or cycle % 10 == 0 or cycle == cycles:
                            snapshot(directory / f'cycle_{cycle:03}',
                                     dict(after, disconnected=disconnected, issues=issues))
                    log.write(f'[{timestamp()}] PASS: {details["passed_cycles"]} '
                              f'FAIL: {details["failed_cycles"]}\n')
                details['phase'] = 'completed'
            finally:
                # A second cancellation must not interrupt reset release or service restoration.
                for number in old_handlers:
                    signal.signal(number, signal.SIG_IGN)
                if reset_attempted:
                    try:
                        reset(1)
                        details['reset_released'] = True
                    except OSError as exc:
                        details['reset_released'] = False
                        restore_errors.append(f'HPM reset: {exc}')
                if restart_monitor:
                    try:
                        service_command('start', run)
                        details['monitor_restored'] = True
                    except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
                        details['monitor_restored'] = False
                        restore_errors.append(str(exc))
        verdict = result('fail' if details['failed_cycles'] else 'pass',
                         f'HPM reset cycles: {details["passed_cycles"]} passed, '
                         f'{details["failed_cycles"]} failed',
                         value=details['passed_cycles'], unit='cycles', details=details)
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError, TestInterrupted) as exc:
        details['error'] = str(exc)
        verdict = result('error', f'HPM stress test stopped ({details["phase"]}): {exc}',
                         details=details)
    finally:
        for number, handler in old_handlers.items():
            signal.signal(number, handler)
    if restore_errors:
        details['restore_errors'] = restore_errors
        verdict = result('error', 'Could not restore HPM test state: ' + '; '.join(restore_errors),
                         details=details)
    if directory is not None:
        try:
            (directory / 'result.json').write_text(
                json.dumps(verdict, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        except OSError as exc:
            verdict = result('error', f'Cannot save HPM stress result: {exc}', details=details)
    return verdict


if __name__ == '__main__':
    print(json.dumps(probe(**plugin_params()), ensure_ascii=False))
