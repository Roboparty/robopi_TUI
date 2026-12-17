# SPDX-License-Identifier: GPL-3.0
# Copyright (C) 2026 wentywenty

"""Render plugin test menus, prompts and reports in the TUI."""

import json
import os
from pathlib import Path
import re
import socket
import subprocess
import sys

_HERE = str(Path(__file__).resolve().parent)
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
from result_formatter import format_raw_json, format_report


SOURCE_EXECUTOR = Path(__file__).resolve().parent.parent / 'loader' / 'plugin_executor.py'
EXECUTOR = (SOURCE_EXECUTOR if SOURCE_EXECUTOR.is_file() else
            Path(__file__).with_name('loader') / 'plugin_executor.py')


def command(args, timeout=10, input_data=None):
    try:
        completed = subprocess.run(args, capture_output=True, text=True, timeout=timeout,
                                   input=input_data,
                                   env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'},
                                   check=False)
        return completed.returncode, completed.stdout.strip(), completed.stderr.strip()
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 1, '', str(exc)


def load_catalog(runner=EXECUTOR, save=None, develop=False):
    if save is None:
        save = os.geteuid() == 0
    rc, payload, error = command(['python3', str(runner), '--env', 'tui',
                                  '--client-id', socket.gethostname(), '--list',
                                  *(['--include-all'] if develop else []),
                                  *([] if save else ['--no-save'])])
    if rc:
        raise ValueError(error or 'Could not list plugins')
    try:
        return json.loads(payload)['tests']
    except (ValueError, KeyError, TypeError) as exc:
        raise ValueError('Invalid plugin catalog') from exc


def plugin_tests_menu(ui, runner=EXECUTOR, selected=None, category=None, develop=False,
                      allow_testing=False):
    if not runner.is_file():
        ui.message('Tests', f'Test runner not installed: {runner}')
        return
    while True:
        try:
            tests = load_catalog(runner, develop=develop)
        except ValueError as exc:
            ui.message('Tests', str(exc))
            return
        if category:
            tests = [test for test in tests if test.get('category', 'system') == category]
        if not develop:
            allowed_lifecycles = {'official', 'testing'} if allow_testing else {'official'}
            tests = [test for test in tests if test['lifecycle'] in allowed_lifecycles]
        if not tests:
            ui.message('Tests', 'No tests installed.')
            return
        items = ([('all', 'Run eligible batch checks')] if not category else [])
        items.extend((test['id'], f"[{test.get('category', 'Board')}] "
                      f"{test['name']} v{test['version']} [{test['lifecycle']}]"
                      + ('' if 'tui' in test['clients'] else ' [csharp only]')
                      + ('' if test['available'] else ' [unavailable]')) for test in tests)
        choice = selected or ui.menu(category or 'Board plugins', items)
        if choice is None:
            return
        chosen = next((test for test in tests if test['id'] == choice), None)
        if selected and not chosen:
            ui.message('Tests', f'Test {selected} is not installed.')
            return
        if chosen and 'tui' not in chosen['clients']:
            ui.message('Tests', f'Test {choice} is only available to another client.')
            if selected:
                return
            continue
        if chosen and chosen['lifecycle'] == 'deprecated':
            ui.message('Tests', f'Test {choice} is deprecated and cannot run.')
            if selected:
                return
            continue
        if chosen and chosen.get('safety') == 'active' and os.geteuid() != 0:
            ui.message('Permission required', 'Run sudo robopi-tui for active plugins.')
            if selected:
                return
            continue
        extra = []
        if chosen and chosen.get('inputs'):
            params = {}
            cancelled = False
            for field in chosen['inputs']:
                if any(params.get(key) != expected
                       for key, expected in field.get('when', {}).items()):
                    continue
                label = field['label']
                if field['type'] == 'choice':
                    value = ui.menu(label, [(item, item) for item in field['choices']])
                elif field['type'] == 'boolean':
                    value = ui.yes(label, label)
                elif field['type'] == 'secret':
                    value = ui.dialog('--title', label, '--passwordbox', label, '11', '76',
                                      capture=True)
                else:
                    default = str(field.get('default', ''))
                    value = ui.input(label, label, default)
                if value is None:
                    cancelled = True
                    break
                if value == '' and field.get('required'):
                    ui.message(label, 'A value is required.')
                    cancelled = True
                    break
                if value == '' and not field.get('required'):
                    continue
                if field['type'] == 'integer':
                    try:
                        value = int(value)
                    except ValueError:
                        ui.message(label, 'Enter an integer.')
                        cancelled = True
                        break
                    if value < field.get('minimum', value) or value > field.get('maximum', value):
                        ui.message(label, 'Value is outside the allowed range.')
                        cancelled = True
                        break
                elif field['type'] in ('text', 'secret') and field.get('pattern'):
                    if not re.fullmatch(field['pattern'], value):
                        ui.message(label, 'Value has an invalid format.')
                        cancelled = True
                        break
                params[field['name']] = value
            if cancelled:
                if selected:
                    return
                continue
            secret = any(field['type'] == 'secret' for field in chosen['inputs'])
            extra = ['--params-stdin'] if secret else [
                '--params', json.dumps(params, ensure_ascii=False)]
            input_data = json.dumps(params, ensure_ascii=False) if secret else None
        else:
            input_data = None
        if chosen and chosen.get('safety') == 'active':
            warning = chosen.get('confirm') or f"Run {chosen['name']} on this board?"
            if not ui.yes('Active board test', warning):
                if selected:
                    return
                continue
        if hasattr(ui, 'infobox'):
            label = f"{chosen['id']} {chosen['name']}" if chosen else 'all eligible checks'
            ui.infobox('Running', f'Running {label}...\nPlease wait.')
        save_flag = [] if getattr(os, 'geteuid', lambda: 0)() == 0 else ['--no-save']
        rc, payload, error = command(['python3', str(runner), '--env', 'tui',
                                      '--client-id', socket.gethostname(), '--run', choice,
                                      *save_flag, *extra], timeout=None, input_data=input_data)
        if rc:
            ui.message('Tests', error or 'Test run failed.')
            if selected:
                return
            continue
        try:
            report = json.loads(payload)
            if not isinstance(report, dict) or 'results' not in report or 'outcome' not in report:
                raise ValueError('Invalid test report')
            saved_path = None
            for line in error.splitlines():
                if line.startswith('Saved report: '):
                    saved_path = line.split('Saved report: ', 1)[1].strip()
                    break
            width = ui.content_width() if hasattr(ui, 'content_width') else 82
            formatted = format_report(report, saved_path=saved_path, width=width)
            raw_json = format_raw_json(report)
            if hasattr(ui, 'output_with_raw'):
                ui.output_with_raw('Test results', formatted, raw_json)
            else:
                ui.output('Test results', formatted)
        except (ValueError, KeyError, TypeError):
            ui.message('Tests', 'Invalid test report.')
        if selected:
            return
