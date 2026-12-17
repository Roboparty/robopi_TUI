# 插件开发指南与 `PLUGIN` 字段规范

本文件说明如何修改、新增和验证 RoboPi TUI 插件，以及 `PLUGIN` 元数据、输入参数与返回结果的完整契约。所有已注册插件的生命周期、客户端、依赖和判据见自动生成的 [plugins/STATUS.md](STATUS.md)。

> 以下命令均在**仓库根目录**执行。修改任意插件的 `PLUGIN` 字典后，必须运行 `python3 loader/generate_plugin_status.py --write` 同步状态清单，并用 `--check` 确认一致。

---

## 一、修改现有插件

1. **按编号定位文件**：先在 [STATUS.md](STATUS.md) 中查找编号，再打开对应的 `plugins/NNN-name.py`（如 `RP001` 对应 [001-board_temperature.py](001-board_temperature.py)）。不要只凭菜单显示名猜测文件，也不要修改已有编号或文件名前缀。
2. **同步元数据与代码**：
   - 修改展示名称、适用板卡或能力要求时，编辑顶层 `PLUGIN` 字典。
   - 修改检测逻辑或通过标准时，**必须同步更新 `PLUGIN['documentation']['criterion']`、`probe()` 实现和对应单元测试**，并手动递增 `PLUGIN['version']`。`documentation` 仅用于展示和生成文档，不参与执行判定。
3. **检查联动字段**：
   - 修改 `inputs` 时，同步核对 `probe()` 形参与底部 `plugin_params()` 调用。
   - 修改 `depends_on` 时，确认前置插件的 `clients` 覆盖本插件的全部客户端。
   - 修改副作用时，重新评估 `kind`、`safety`、`batch`、`confirm`、`timeout_s` 与现场验收条件。
4. **板端临时修改说明**：`sudo robopi-tui` → **Plugin metadata**（实现位于 `loader/plugin_metadata.py`）可在线编辑 `PLUGIN` 字段并经全量校验后写回 `.py` 文件，但不能修改 `probe()` 代码，且软件包升级可能覆盖板端改动；长期变更应提交源码并重新打包。

---

## 二、新增插件

### 1. 选号与建文件

- 先查看 [STATUS.md](STATUS.md) 确认空号：`RP057` 保留给模板示例（`loader/examples/057-example.py`），当前 `RP001`–`RP085`（除 `RP057`）均已占用，**新增插件请从 `RP086` 起顺延**。不要复用或重排旧编号。
- 文件命名固定为 `plugins/NNN-snake_case.py`（全小写字母、数字和下划线），其中 `NNN` 必须与 `PLUGIN['id'] = 'RPNNN'` 完全一致，且不能是符号链接。
- 新文件会被加载器自动发现，无需修改 TUI 菜单、注册表或 Debian 打包清单。

### 2. 可运行插件示例

以下示例从 [057-example.py](../loader/examples/057-example.py) 演化而来，只读检查 `/etc/machine-id` 是否为 32 位小写十六进制（在判据中明确不验证设备唯一性）：

```python
#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0
# Copyright (C) 2026 your-name

"""Check that the local machine ID has the expected format."""

import json
from pathlib import Path
import re

from loader.plugin_helpers import result


PLUGIN = {
    'id': 'RP068',
    'station': ['robopi2', 'rdkx5', 'opi5pro', 'jetson'],
    'clients': ['tui', 'csharp'],
    'author': 'your-name',
    'name': 'Machine ID format',
    'documentation': {
        'title': '机器 ID 格式',
        'criterion': '/etc/machine-id 包含 32 位小写十六进制；不验证设备唯一性。',
    },
    'version': '1.0',
    'lifecycle': 'testing',
    'kind': 'test',
    'generic': True,
    'category': 'System',
    'batch': False,
    'safety': 'passive',
    'requires': [],
    'depends_on': [],
    'timeout_s': 5,
}


def probe(path=Path('/etc/machine-id')):
    try:
        machine_id = path.read_text(encoding='ascii').strip()
    except (OSError, UnicodeError) as exc:
        return result('fail', f'Cannot read machine ID: {exc}')
    if not re.fullmatch(r'[0-9a-f]{32}', machine_id):
        return result('fail', 'Machine ID is not 32 lowercase hex digits')
    return result('pass', 'Machine ID format is valid')


if __name__ == '__main__':
    print(json.dumps(probe(), ensure_ascii=False))
```

编写要点：
- 将 `author` 替换为实际编写人；`station` 只填写确实打算支持的板卡，不要盲目照抄模板。
- 新插件默认设 `lifecycle='testing'`、`batch=False`，待板端验收后再决定是否纳入批量（`batch=True`）或晋升 `official`。
- 需要外部输入时，在 `PLUGIN['inputs']` 声明字段并在入口使用 `probe(**plugin_params())`（参考 [026-network_ping.py](026-network_ping.py)）。不需要输入时直接调用 `probe()`，不要调用 `plugin_params()`。
- 选择正确的 `kind` 与 `safety`：
  - 纯只读观察：`kind='test'`, `safety='passive'`
  - 定向只读协议查询：`kind='test'`, `safety='query'`
  - 任何改变板端状态的操作（配置、重启、刷写等）：`safety='active'`，且必须设 `clients=['tui']`、`batch=False` 并提供清晰的 `confirm` 风险提示。
- 无法自动给出通过/失败结论的快照或目视检查，返回 `needs_review`，不要把“打印信息成功”当作 `pass`。
- 如需写入运行期缓存（如编译产物），请使用私有 `0700` 目录（如 `/var/cache/robopi-tui/<name>`）并做好回退，不要把可执行或编译产物直接缓存到全局可写的 `/tmp`。

### 3. 配套离线单元测试示例

在本地 `loader/tests/`（不纳入 Git 跟踪、不打入 `.deb`）下编写基于标准库 `unittest` 的离线测试，通过依赖注入或 mock 覆盖正常、缺失与异常路径，不依赖板端真实文件：

```python
from pathlib import Path
import runpy
import unittest
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parents[2]
probe = runpy.run_path(str(ROOT / 'plugins' / '068-machine_id.py'))['probe']


class MachineIdTests(unittest.TestCase):
    def test_valid_id(self):
        path = Mock()
        path.read_text.return_value = 'a' * 32 + '\n'
        self.assertEqual(probe(path)['status'], 'pass')

    def test_missing_file(self):
        path = Mock()
        path.read_text.side_effect = FileNotFoundError('missing')
        self.assertEqual(probe(path)['status'], 'fail')

    def test_bad_format(self):
        path = Mock()
        path.read_text.return_value = 'not-an-id'
        self.assertEqual(probe(path)['status'], 'fail')
```

---

## 三、`PLUGIN` 元数据字段规范

`PLUGIN` 必须是模块顶层**唯一一次赋值**的**字面量字典**（允许 `ast.literal_eval` 静态解析，列目录时不导入也不执行模块代码），各字段分行排版便于阅读与维护。

### 顶层字段

| 字段 | 必填 | 规则与说明 |
| --- | --- | --- |
| `id` | 是 | `RP` 加三位数字（如 `'RP068'`），必须与文件名前缀一致；停用后不复用、不重排。 |
| `station` | 是 | 非空去重板卡列表，当前标准名称：`robopi2`、`rdkx5`、`opi5pro`、`jetson`（正则 `[a-z][a-z0-9_-]*`）。**当 `generic=False` 时，加载器会校验当前板型是否在 `station` 中**，不匹配则标记不可用（`station:<board>`）并跳过。声明板卡不代表已完成实机验收。 |
| `clients` | 是 | 非空去重列表，元素仅限 `'tui'`、`'csharp'`。**凡 `kind='action'` 或 `safety='active'`，必须为 `['tui']`**。 |
| `author` | 是 | 非空编写人标识。 |
| `name` | 是 | 非空英文/界面展示名称，显示在 TUI 菜单、目录和 JSON 报告中。 |
| `documentation` | 是 | 仅包含两个非空字符串键：`title`（清单中文名）与 `criterion`（通过判据及未覆盖边界）。`STATUS.md` 直接由此生成。 |
| `version` | 是 | 非空插件版本号字符串（如 `'1.0'`），独立于 `debian/changelog` 包版本，报告中记为 `plugin_version`。改动逻辑或判据时手动递增。 |
| `lifecycle` | 是 | `'testing'`、`'official'` 或 `'deprecated'`。废弃项可列出但禁止执行。 |
| `kind` | 否 | `'test'`（默认）或 `'action'`。 |
| `generic` | 否 | 布尔值，默认 `False`。`True` 表示不依赖 RoboPi 专有硬件/路径，可在非 arm64 通用 Linux（x86/amd64）上运行，且不触发 `station` 限制。注意：`generic=True` 的插件不能依赖 `generic=False` 的前置项。 |
| `category` | 否 | 菜单分类，单值字符串，默认 `'system'`。用于 TUI 二级菜单，每个插件只出现一次。取值：`system`、`network`、`interfaces`、`usb`、`serial`、`display`、`motor`、`ai`、`addon`、`bms`。 |
| `component` | 否 | deb 组件归属，字符串或字符串数组，默认 `['bsp']`。仅用于状态清单/报表，不参与菜单分组。取值：`bsp`、`rpserver`、`motor`、`imu`、`dts`、`inference`、`addon`、`bms`；数组表示跨组件（如 `['motor', 'bsp']`）。 |
| `batch` | 否 | 布尔值，`test` 默认 `True`、`action` 默认 `False`。`False` 不参与 `--run all`；即使 `batch=True`，`safety='active'` 项在 `--run all` 中也会跳过。 |
| `safety` | 是 | `'passive'`（只读观察）、`'query'`（定向只读协议请求）或 `'active'`（修改状态，仅允许显式指定编号运行）。 |
| `confirm` | 否 | 确认提示字符串，默认 `''`。主动项应写明操作影响与恢复条件。 |
| `requires` | 否 | 运行环境/硬件能力列表，默认 `[]`，缺少任一能力则标记不可用并跳过。支持的能力见下表。 |
| `capabilities` | 否 | 产品硬件能力列表，默认 `[]`。当 `/etc/roboparty/product.json`（或板型默认配置）将某项设为 `false` 时跳过。支持：`bms`、`camera`、`addon`、`hipnuc`、`hpm`、`lro`、`adb`、`head`、`hand`、`lidar`。 |
| `depends_on` | 否 | 去重的 `RPnnn` 列表，默认 `[]`，不可成环。前置项仅 `pass` 时放行，且前置项的 `clients` 必须包含本插件的全部客户端。 |
| `timeout_s` | 否 | 正整数秒，默认 `10`。`passive`/`query` 上限 `30`，`active` 上限 `3600`。 |
| `inputs` | 否 | 输入参数定义列表，默认 `[]`。TUI 据此动态生成输入表单，执行器再次校验。 |

### `requires` 支持的能力名（17 项）

| 能力名 | 检测依据（`loader/plugin_catalog.py:has_capability`） |
| --- | --- |
| `thermal` | 存在 `/sys/class/thermal/thermal_zone*/temp` |
| `network` | `/sys/class/net` 下存在非 `lo` 网卡 |
| `usb` | 存在 `/sys/bus/usb/devices/*/idVendor` |
| `can` | `/sys/class/net` 下存在 `can[0-9]+` 接口 |
| `udc` | 存在 `/sys/class/udc/*/state` |
| `drm` | 存在 `/sys/class/drm/card*-*/status` |
| `gpio` | `/sys/kernel/debug/gpio` 可读或系统存在 `gpioinfo` |
| `serial` | `/dev` 下存在 `ttyS*` / `ttyAMA*` / `ttyUSB*` / `ttyACM*` |
| `apt` | 系统存在 `apt-get` |
| `jetson` | 存在 `/etc/nv_tegra_release` 或 `/dev/nvhost-gpu` |
| `pcie` | 存在 `/sys/bus/pci/devices` 目录 |
| `rtc` | 存在 `/sys/class/rtc/rtc*` |
| `systemd` | 系统存在 `systemctl` |
| `npu` | `/dev/vipcore`（A733）、`/dev/bpu*`（RDK X5）、`/dev/rknpu*` 或 `librknnrt.so`（RK3588）、`libnvinfer`/`trtexec`（Jetson）；`bpu` 为兼容别名 |
| `bluetooth` | 存在 `/sys/class/bluetooth/hci*` 或 `bluetoothctl` |
| `ethernet` | `/sys/class/net/*/device` 且不是 `lo`/`can*`/`wlan*` |
| `gpu` | 存在 `/dev/dri/card*`、`/dev/dri/renderD*` 或 `/dev/nvidia*` |

### `inputs` 字段规范

`inputs` 每项为字典，必填唯一的 `name`（正则 `[a-z][a-z0-9_]*`）、非空 `label` 和 `type`：

| 键 | 规则 |
| --- | --- |
| `type` | `'text'`、`'secret'`、`'choice'`、`'integer'`、`'boolean'`。 |
| `choices` | `type='choice'` 时必填，非空字符串数组。 |
| `required` | 布尔值；必填且未提供值时校验失败。 |
| `default` | 必须匹配 `type` 及对应范围/选项。 |
| `pattern` | 仅限 `'text'` 或 `'secret'`，合法正则表达式。 |
| `minimum` / `maximum` | 仅限 `'integer'`，整数上下界（`minimum <= maximum`）。 |
| `when` | 条件字典（`{其他字段名: 期望值}`），满足条件时才显示并接受该字段。 |

> 含 `secret` 字段的插件只能经 `--params-stdin` 传入 JSON，执行器会拒绝 `--params`，并在报告中自动脱敏原值与默认值；插件自身也不得把敏感值打印到 `message`、`details` 或日志中。

---

## 四、返回值契约

插件在独立子进程中运行（带 `PYTHONDONTWRITEBYTECODE=1`），**stdout 必须且只能输出一个 JSON 对象**：

```json
{
  "status": "pass",
  "message": "简明结论文本",
  "value": null,
  "unit": null,
  "details": {}
}
```

- `status`（必填）：`'pass'`、`'fail'`、`'needs_review'`、`'skip'`、`'error'`。
- `message`（必填）：字符串。
- `value`（可选）：有限数值（不可为 `NaN`/`Inf`）或 `null`。
- `unit`（可选）：字符串或 `null`。
- `details`（可选）：JSON 对象，建议返回结构化证据，供 TUI 表格渲染与上位机留档；返回 `'error'` 时也请在 `details` 中记录失败阶段与原始错误，执行器会完整保留。
- 推荐使用 `loader.plugin_helpers.result(status, message, value=None, unit=None, details=None)` 构造返回值，并用 `print(json.dumps(..., ensure_ascii=False))` 输出；调试信息写 `stderr`。

---

## 五、本地校验与实机验收流程

完成插件代码与本地单元测试后，按以下顺序在仓库根目录执行：

```bash
python3 loader/plugin_validator.py
python3 loader/plugin_validator.py --directory loader/examples
# 本地保留 loader/tests/ 时运行回归测试
python3 -m unittest discover -s loader/tests -v
python3 loader/generate_plugin_status.py --write
python3 loader/generate_plugin_status.py --check
python3 loader/plugin_executor.py --list --no-save
```

验收要点：
1. **静态校验**：`plugin_validator.py` 检查命名、字面量 `PLUGIN` 字段、依赖闭环、客户端一致性与 `__main__` 入口，不运行插件代码。
2. **TUI 菜单显示**：TUI 默认展示 `official` 插件；若当前无任何 `official` 插件，主菜单会自动回退展示 `testing` 插件。任何时候开启 **Developer mode** 都可查看全部插件（包括 `testing`、`deprecated` 与仅 C# 项）。
3. **板端单项验证**：确认现场条件与 `safety` 后，指定单项编号运行：
   ```bash
   python3 loader/plugin_executor.py --run RP068 --no-save
   ```
   禁止用 `--run all` 验证新插件。`--no-save` 只关闭执行器报告归档，不控制插件自身日志。
4. **报告与验收记录**：
   - 报告默认保存至 `/var/lib/robopi-tui/reports/<时间>_<run_id>.json`（调用索引在 `reports/calls/`），按硬件 SN 同步写入轻量验收索引至 `/var/lib/robopi-tui/acceptance/sn-<serial>/`（无 SN 时回退 `machine-<machineId>/`）。
   - 报告与验收目录采用 `0755`、文件采用 `0644` 原子写入（禁止符号链接与组/全局写权限）；非 root 在 TUI 中运行只读项时自动附加 `--no-save`。
   - 目录与报告的 `schema_version` 为 **3**；退出码 `0` 不代表测试通过，调用方必须检查整体 `outcome` 与每项 `results[].result`。
5. **晋升 `official`**：只有完成目标板卡与工装实机验收后，才由维护者将 `lifecycle` 从 `'testing'` 改为 `'official'` 并重新生成 [STATUS.md](STATUS.md)；单次 `pass` 不会自动晋级。
