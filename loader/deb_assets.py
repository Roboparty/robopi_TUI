# SPDX-License-Identifier: GPL-3.0
# Copyright (C) 2026 wentywenty

"""Assets shipped by the RoboParty debs, used to enrich board tests.

Keep this list in sync with deb/*/debian/rules: package names, systemd units,
and the files each package installs. Plugins only read the local state.
"""

import subprocess
from pathlib import Path

# Packages expected on every RoboParty robot image.
CORE_PACKAGES = (
    'roboparty-base',
    'roboparty-motors',
    'roboparty-inference',
    'roboparty-rp-server',
    'roboparty-deploy',
    'roboparty-start',
    'roboparty-description',
    'robopi-tui',
)

# Optional packages by product capability.
CAPABILITY_PACKAGES = {
    'bms': ('roboparty-bms',),
    'addon': ('robopi-addon',),
    'hipnuc': ('roboparty-imu',),
    'lro': ('roboparty-motors',),
}

# Systemd units installed by the debs and the package that owns them.
UNIT_PACKAGES = {
    'bms.service': 'roboparty-bms',
    'bms_ota.service': 'roboparty-bms',
    'rp-server.service': 'roboparty-rp-server',
    'rp-btwifi.service': 'roboparty-rp-server',
    'rp-joy-bridge.service': 'roboparty-rp-server',
    'robopi-wifi-ap.service': 'roboparty-start',
    'robopi-hw-test.service': 'robopi-addon',
    'robopi-pmic-monitor.service': 'robopi-addon',
    'robopi-sig-key.service': 'robopi-addon',
    'robopi-usb-wifi.service': 'robopi-addon',
    'robopi-wifi-autoselect.service': 'robopi-addon',
    'robopi-ethernet-mac.service': 'robopi-addon',
    'robopi-ethernet-static.service': 'robopi-addon',
    'robopi-bms-gpio.service': 'robopi-addon',
}

# Representative files each package installs.
KEY_PATHS = {
    '/opt/roboparty/setup.bash': 'roboparty-base',
    '/usr/lib/python3/dist-packages/roboparty.pth': 'roboparty-base',
    '/opt/roboparty/bin/start_robot.sh': 'roboparty-start',
    '/opt/roboparty/bin/ros_environment.sh': 'roboparty-start',
    '/opt/roboparty/bin/init_imu.sh': 'roboparty-imu',
    '/opt/roboparty/lib/python3/dist-packages/rp_server': 'roboparty-rp-server',
}


def packages(query=None):
    """Return {package: version} for installed RoboParty packages."""
    if query is None:
        def query():
            return subprocess.run(
                ['dpkg-query', '-W', '-f=${binary:Package}\t${Version}\t${Status}\n'],
                capture_output=True, text=True, timeout=5, check=False)
    try:
        completed = query()
    except (OSError, subprocess.TimeoutExpired):
        return {}
    if completed.returncode:
        return {}
    result = {}
    for line in completed.stdout.splitlines():
        parts = line.split('\t')
        if len(parts) != 3 or parts[2] != 'install ok installed':
            continue
        name = parts[0].split(':', 1)[0]
        if name.startswith(('roboparty-', 'robopi-')):
            result[name] = parts[1]
    return result


def version(name, query=None):
    """Installed version of one package, or None."""
    if query is None:
        def query():
            return subprocess.run(
                ['dpkg-query', '-W', '-f=${Version}\t${Status}\n', name],
                capture_output=True, text=True, timeout=5, check=False)
    try:
        completed = query()
    except (OSError, subprocess.TimeoutExpired):
        return None
    if completed.returncode:
        return None
    fields = (completed.stdout or '').strip().split('\t')
    if len(fields) != 2 or fields[1] != 'install ok installed':
        return None
    return fields[0]


def missing(packages_map, names):
    return [name for name in names if name not in packages_map]


def _unit_tables(run):
    """Parse list-units and list-unit-files once, fast and read-only."""
    units, files = {}, {}
    try:
        completed = run(['systemctl', 'list-units', '--all', '--type=service',
                         '--no-legend', '--plain', '--no-pager'],
                        capture_output=True, text=True, timeout=4, check=False)
        if completed.returncode == 0:
            for line in (completed.stdout or '').splitlines():
                parts = line.split(None, 4)
                if len(parts) >= 3:
                    units[parts[0]] = {'load': parts[1], 'active': parts[2]}
    except (OSError, subprocess.TimeoutExpired):
        pass
    try:
        completed = run(['systemctl', 'list-unit-files', '--type=service',
                         '--no-legend', '--no-pager'],
                        capture_output=True, text=True, timeout=4, check=False)
        if completed.returncode == 0:
            for line in (completed.stdout or '').splitlines():
                parts = line.split()
                if len(parts) >= 2:
                    files[parts[0]] = parts[1]
    except (OSError, subprocess.TimeoutExpired):
        pass
    return units, files


def unit_states(units=UNIT_PACKAGES, run=None):
    """Return {unit: {load, active, enabled}} for the given units."""
    if run is None:
        run = subprocess.run
    table, enabled = _unit_tables(run)
    states = {}
    for unit in units:
        entry = dict(table.get(unit, {}))
        if unit not in table:
            entry.setdefault('load', 'not-found')
            entry.setdefault('active', 'inactive')
        entry['enabled'] = enabled.get(unit, '')
        states[unit] = entry
    return states


def key_paths(paths=KEY_PATHS):
    return {str(path): Path(path).exists() for path in paths}
