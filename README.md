# RoboPi TUI

RoboPi 板端诊断、测试与配置插件系统（Debian `Architecture: all` 包，`robopi-tui`）。

系统面向 RoboParty 嵌入式板卡（`robopi2`、`rdkx5`、`opi5pro`、`jetson` 系列如 Jetson Orin NX / Nano / AGX Orin），也支持在通用 Linux（x86/amd64）主机上运行通用检查项。TUI 前端本身不写死任何插件编号，仅负责目录展示、参数收集、风险确认与结果渲染；具体检测、诊断与配置全部由编号插件或板端持久任务后端执行。

## 使用方式概览

| 入口 | 命令 | 用途 |
| --- | --- | --- |
| 交互终端 UI | `sudo robopi-tui` | 基于 `dialog` 的交互菜单，支持分类浏览、参数表单、人类可读结果表格与 Raw JSON 切换。 |
| 命令行元数据查询 | `robopi-tui --version` / `robopi-tui --list-features` | 查看包版本（源自 `debian/changelog`）或按分类列出已安装插件名称。 |
| 插件执行器 CLI（schema v3） | `python3 loader/plugin_executor.py --env tui\|csharp --list\|--run <ID\|all>` | 面向脚本与上位机的 JSON 列表/执行接口，支持参数校验、依赖调度与报告归档。 |
| 持久任务 JSON-RPC 2.0（protocol v1） | `robopi-tui rpc --protocol 1` | 供 RoboParty Studio 等上位机经 ADB 调用的公共协议，任务由 systemd 后台托管。详见 [命令行接口与兼容规范](docs/命令行接口与兼容规范.md)。 |
| 旧版 Studio API v1 | `python3 loader/studio_api.py ...` | 兼容旧客户端的保留入口，新接入请使用 `robopi-tui rpc --protocol 1`。 |

安装后的默认路径前缀为 `${ROBOOS_PREFIX:-/opt/roboparty}`：
- 可执行入口：`${ROBOOS_PREFIX:-/opt/roboparty}/bin/robopi-tui`（系统兼容链接 `/usr/bin/robopi-tui`）
- 模块与插件：`${ROBOOS_PREFIX:-/opt/roboparty}/lib/robopi-tui/{loader,plugins,scripts}/`
- 文档与变更日志：`${ROBOOS_PREFIX:-/opt/roboparty}/share/doc/robopi-tui/`

---

## 快速开始

### 1. 板端运行

```bash
# 打开交互终端（只读检测也可非 root 运行，主动修改项需 sudo）
sudo robopi-tui

# 查看版本与功能清单
robopi-tui --version
robopi-tui --list-features

# 通过执行器查看目录或单项运行（--no-save 不写报告归档）
python3 loader/plugin_executor.py --list --no-save
python3 loader/plugin_executor.py --run RP001 --no-save
python3 loader/plugin_executor.py --env csharp --list --no-save
```

### 2. 贡献者修改或新增插件

在仓库根目录操作。本地静态校验与单元测试需要 Python 3 和 `python3-yaml`；构建 Debian 包需要 `debhelper`。

- **修改现有插件**：先在 [plugins/STATUS.md](plugins/STATUS.md) 中查找编号，再编辑对应的 `plugins/NNN-name.py`。调整判据时必须同步更新顶层 `PLUGIN['documentation']['criterion']` 与 `probe()` 实际逻辑——只改文档不会改变行为，只改代码也不会自动刷新清单。
- **新增插件**：先核对 [plugins/STATUS.md](plugins/STATUS.md) 选择下一个未占用编号（`RP057` 保留给模板示例，`RP060`–`RP085` 已占用，当前新增请从 **`RP086`** 起；不得复用或重排旧编号），从 `loader/examples/057-example.py` 复制后改写：

```bash
cp loader/examples/057-example.py plugins/086-example_check.py
# 编辑新文件：文件名 086 对应 PLUGIN['id'] = 'RP086'；实现 probe() 并填写真实判据
python3 loader/plugin_validator.py
python3 loader/generate_plugin_status.py --write
python3 loader/generate_plugin_status.py --check
# 本地保留 loader/tests/ 时运行单元测试
python3 -m unittest discover -s loader/tests -v
python3 loader/plugin_executor.py --list --no-save
```

注意事项：
- 示例模板默认只返回 `skip`，不可直接提交。新插件初始 `lifecycle` 设为 `'testing'`，按实际支持板卡填写 `station`，按实际客户端填写 `clients`（所有 `kind='action'` 或 `safety='active'` 项只能声明 `['tui']`）。
- `--list` 仅通过 AST 读取元数据，不会执行插件代码；实机验证时请使用 `--run RPnnn --no-save` 指定单项并先确认 `safety`、依赖和现场条件，**不要用 `--run all` 验证新插件**。
- 完整源码模板、`PLUGIN` 字段规范、参数声明与验收流程见 [plugins/README.md](plugins/README.md)。

---

## 目录与架构

| 路径 | 职责 |
| --- | --- |
| `TUI/robopi-tui` | CLI 与 `dialog` 主菜单入口（`rpc` 子命令绕过 TUI 依赖直接分发到 `task_protocol.py`）。 |
| `TUI/plugin_test_menu.py` | 插件目录菜单、动态输入表单、主动操作二次确认与执行调度。 |
| `TUI/result_formatter.py` | 插件结果人类可读摘要、对齐表格格式化与 Raw JSON 切换支持。 |
| `loader/plugin_catalog.py` | AST 静态解析 `PLUGIN` 字典、硬件/平台能力检查、非通用插件 `station` 校验、产品能力门控与依赖拓扑排序。 |
| `loader/plugin_executor.py` | 独立子进程执行、依赖放行、参数校验与 `secret` 脱敏、schema v3 JSON 输出、报告归档与验收索引写入。 |
| `loader/board_context.py` | 动态板型识别（`robopi2` / `rdkx5` / `opi5pro` / `jetson`）、镜像家族识别（`armbian` / `jetson` / `generic`）与 CAN 接口查询。 |
| `loader/product_profile.py` | 从 `/etc/roboparty/product.json` 读取产品能力配置，按板型提供默认能力门控。 |
| `loader/package_version.py` | 唯一版本号来源，直接从 `debian/changelog` 解析包版本。 |
| `loader/roboos_env.py` | 解析 `${ROBOOS_PREFIX:-/opt/roboparty}` 安装前缀。 |
| `loader/plugin_metadata.py` | 交互式插件元数据查看/编辑菜单，校验后直接写回 `plugins/NNN-*.py` 中的 `PLUGIN` 字典。 |
| `loader/plugin_validator.py` | 静态契约检查器（不执行任何插件代码）。 |
| `loader/generate_plugin_status.py` | 从各插件 `PLUGIN` 元数据生成并核对 [plugins/STATUS.md](plugins/STATUS.md)。 |
| `loader/plugin_helpers.py` | 插件共享工具：`plugin_params`、`result`、`read_text`、`atomic_write`。 |
| `loader/task_protocol.py`、`task_catalog.py`、`task_runtime.py`、`studio_api.py` | JSON-RPC 2.0 协议分发、任务注册、systemd 瞬态服务持久运行时、共享维护锁及旧版 API v1 兼容适配器。 |
| `loader/board_backend.py`、`board_snapshot.py`、`board_packages.py`、`board_log_cleanup.py`、`apt_prepare.py`、`motor_status.py`、`acceptance.py`、`software_sn.py` | 板端快照、APT 源与内核钉扎准备、全系统升级、HPM 刷写与 CAN 检查、旧日志安全清理、电机只读状态、按 SN 验收索引、整机软件 SN 密钥派生。 |
| `plugins/` | 84 项编号插件（`RP001`–`RP085`，不含保留号 `RP057`）。见 [plugins/STATUS.md](plugins/STATUS.md) 与 [plugins/README.md](plugins/README.md)。 |
| `scripts/` | 独立运维/产线脚本：`deploy_motorlro_params.py`（见 [scripts/README.md](scripts/README.md)）、`provision_software_sn.py`。 |
| `loader/examples/` | 未注册插件模板（`057-example.py`）。 |
| `loader/tests/` | 主机侧 `unittest` 回归测试（仅本地保留，不纳入 Git 跟踪、不随 `.deb` 分发）。 |
| `debian/` | Debian 打包规则、依赖与变更日志。 |

> 元数据编辑的调用路径为：`TUI/robopi-tui` 主菜单 → **Plugin metadata** → `loader/plugin_metadata.py:manage_plugins()` → 校验并写回 `plugins/NNN-*.py` 顶层 `PLUGIN` 字典，不存在独立的插件 `.json` 文件。板端修改可能在软件包升级时被覆盖，持久变更请提交源码。

---

## 插件系统与功能覆盖

当前共包含 **84 项**插件（`RP001`–`RP085`，`RP057` 保留为示例模板），其中 `test` 50 项、`action` 34 项；`generic=True` 34 项；支持 C# 客户端调用 40 项；当前生命周期均为 `testing`。

### 功能类别

菜单分类 `PLUGIN['category']` 是单值，按“测什么”分组，每个插件只出现一次；deb 组件归属放在 `component` 数组里，只用于状态清单和报表。

| 分类 | 覆盖内容 |
| --- | --- |
| **system** | 板温、镜像身份、APT/包、序列号、主机名/时区/locale、CPU、密码/自动登录/sudo、journal、根目录 Overlay、boot 分区、Systemd、PCIe、RTC、系统快照、TUI 更新、整机 SN、产品身份。 |
| **network** | 网口清单与连通性、Wi-Fi 连接/诊断/省电、蓝牙诊断与配对、有线链路/iperf3、SSH/VNC、代理、可预测网卡名、链路本地回退。 |
| **interfaces** | CAN 清单、HiPNUC、ADB gadget、GPIO、设备树 Overlay、Jetson CAN pinmux。 |
| **usb** | USB 设备清单、USB 3.0 Hub、GSUSB USB-CAN。 |
| **serial** | 串口清单、getty、收发/回环/互测、RS485。 |
| **display** | 显示连接器、熄屏。 |
| **motor** | HPM EtherCANFD 刷写/复位压测、LRO 参数写入、电机错误快照。 |
| **ai** | NPU 模型加载与单帧推理、GPU 设备与渲染器、Jetson GPU/CUDA/TensorRT。 |
| **imu** | IMU 型号组装配置（RP073）。 |
| **addon** | 灯板/Addon 就绪、LED 目视、SIG 双输出。 |
| **bms** | BMS 端口、服务与实时数据、固件版本、重启通信。 |

`component` 取值与 deb 组件对齐：`bsp`、`rpserver`、`motor`、`imu`、`dts`、`inference`、`addon`、`bms`；一个插件可声明多个组件。

### 平台适配与三层过滤

1. **架构过滤（`generic`）**：
   - arm64 板卡暴露全部插件；
   - 非 arm64 主机（x86/amd64）只列出并运行 `generic=True` 的插件（当前 35 项），板卡专用项隐藏。
   - 可用环境变量 `RP_TUI_GENERIC=1/0` 覆盖自动判定（主机侧测试通常固定为 `0`）。
2. **板卡 `station` 匹配**：
   - `loader/board_context.py` 按 `/etc/armbian-release` → `/proc/device-tree/model` → `/etc/nv_tegra_release` 动态识别当前板型（`robopi2`、`rdkx5`、`opi5pro`、`jetson`）。
   - 对于 `generic=False` 的板卡专用插件，`loader/plugin_catalog.py` 会校验当前板型是否在 `PLUGIN['station']` 中；不在则标记为不可用（缺失 `station:<board>`）并跳过。
   - 当前分布：四板通用 36 项、五板通用 30 项（含 `robopi5`）、`robopi2/rdkx5/opi5pro` 12 项、`robopi2/rdkx5/opi5pro/robopi5` 1 项、仅 `robopi2` 3 项（`RP014`、`RP024`、`RP025`）、仅 `jetson` 2 项（`RP062`、`RP066`）。
3. **运行能力与产品门控（`requires` + `capabilities`）**：
   - `requires` 检查当前系统是否存在对应硬件或工具（`thermal`、`network`、`usb`、`can`、`udc`、`drm`、`gpio`、`serial`、`apt`、`jetson`、`pcie`、`rtc`、`systemd`、`npu`、`bluetooth`、`ethernet`、`gpu`），缺失则跳过。
   - `capabilities` 按 `/etc/roboparty/product.json` 进行产品级裁剪（支持 `bms`、`camera`、`addon`、`hipnuc`、`hpm`、`lro`、`adb`、`head`、`hand`、`lidar`）。未配置时按板型推导默认值：`robopi2`/`opi5pro`→`rp1`、`rdkx5`→`rpo`、`jetson`→`jetson`（仅 `adb=True`，其余外设能力默认 `False`）。

### TUI 展示与执行语义

- **菜单可见性**：TUI 默认仅显示 `official` 插件；当系统中尚无任何 `official` 插件时，主菜单自动回退显示 `testing` 插件并给出提示；切换 **Developer mode** 可浏览全部 84 项（含 `All plugins`、`deprecated` 和仅 C# 项）。废弃项和仅 C# 项在 TUI 中禁止运行。
- **终端体验**：弹窗尺寸随终端大小动态调整；运行期间显示进度提示框；执行完成后通过 `TUI/result_formatter.py` 渲染摘要和对齐表格，并可通过底部 **Raw JSON** 按钮切换原始 JSON 报告。
- **隔离与结果语义**：
  - 每次插件运行均启动独立子进程并启用 `PYTHONDONTWRITEBYTECODE=1`（防止在 `adb shell` 等环境下生成全局可写 `__pycache__`）。
  - 前置依赖仅在 `pass` 时放行后续项；`--run all` 只运行 `batch=True` 的非主动项，`active` 项必须显式指定编号。
  - 单项状态为 `pass`、`fail`、`needs_review`、`skip`、`error`；整体结论为 `pass`、`fail`、`incomplete`。单次 `pass` 不会自动将 `testing` 晋升为 `official`。
  - 硬件专项插件必须动态探测设备，不存在时返回 `skip`，不得把单板固定接口或 VID/PID 硬编码到跨板插件中。

---

## 接口、持久任务与日志归档

### 1. 插件执行器 JSON CLI（schema v3）

上位机可通过 ADB 直接调用执行器：

```bash
python3 ${ROBOOS_PREFIX:-/opt/roboparty}/lib/robopi-tui/loader/plugin_executor.py \
  --env csharp --client-id LINE-PC-01 --list

python3 ${ROBOOS_PREFIX:-/opt/roboparty}/lib/robopi-tui/loader/plugin_executor.py \
  --env csharp --client-id LINE-PC-01 --run RP001 --no-save
```

- `schema_version` 为 **3**；`--list` 返回 `tests[]`，`--run` 返回设备身份、起止时间、整体 `outcome`、计数及 `results[]`。
- `--env csharp` 目录仅包含允许 C# 调用的 **33 项**只读/查询插件；所有配置动作和 `active` 项均限定 `clients=['tui']`，调度器会拒绝 C# 执行。
- 进程退出码 `0` 仅表示成功生成报告，调用方必须检查顶层 `outcome` 与每项 `results[].result`。
- 含 `secret` 字段的插件只能通过 `--params-stdin` 传入 JSON，参数原值与秘密默认值在报告中自动脱敏；`inputs[].when` 控制条件字段显示。
- 历史兼容：旧版 `loader/runner.py` 已更名为 `loader/plugin_executor.py`，JSON 协议未变。

### 2. 持久任务 JSON-RPC 2.0（`robopi-tui rpc --protocol 1`）

公共任务入口无 HTTP 服务、无常驻端口，每次调用从 stdin 读取一行 JSON-RPC 2.0 请求并向 stdout 输出一行响应。完整协议、方法清单、错误码与兼容矩阵见 [docs/命令行接口与兼容规范.md](docs/命令行接口与兼容规范.md)。

核心机制：
- **允许任务**：`packages-check`、`apt-upgrade`、`hpm-flash`、`can-check`、`pipeline`（`RP006`、`RP024` 终端插件也复用同一持久任务后端）；另提供只读 `snapshot.get` 与只读 `motors.get`（仅读取驱动反馈，不使能、不发送 CAN 帧）。
- **APT 升级准备（1.1.9 起）**：`loader/apt_prepare.py` 在升级前自动钉扎 Armbian rockchip64 内核/DTB（`/etc/apt/preferences.d/robopi2-kernel.pref`）、将 `ros2.sources` 切换至 TUNA 镜像并按需对齐内核版本；系统升级使用 `apt-get --with-new-pkgs --no-remove` 与 `--force-confnew`，结果核对 `roboparty-base`、`roboparty-bms`、`roboparty-analyze`、`robopi-addon`、`robopi-tui` 五包。
- **HPM 与 CAN 配置检查**：HPM 刷写自动选择 `roboparty-analyze` 包内唯一 `ethercanfd*.bin` 并调用 `flash_hpm.sh`，核验正常 USB `1209:2323` 连续两次出现且同一设备 `gs_usb` 下的 `can0`–`can3` 齐备；同时独立只读核查 UP、FD、1M/5M、MTU 72、txqlen 10000 和 `ERROR-ACTIVE`，配置异常时记为 `needs_review` 而不修改接口。
- **日志空间保护**：包操作前若 `/var/log` 可用不足 8 MiB，`loader/board_log_cleanup.py` 仅对已结束 ≥60 秒、无进程占用且无符号链接的旧 analyze 会话目录安全归档至私有 `/var/lib/robopi-tui/legacy-log-archives/` 后再清理；无法安全释放到 2 MiB 时中止升级。
- **systemd 后台托管与中断锁**：任务启动前冻结 `loader/` 与 `plugins/` 到私有目录 `/var/lib/robopi-tui/studio-jobs/<UUID>/`，交由 systemd 瞬态服务运行，断开 ADB 或关闭上位机不会取消写入。板端重启或异常退出会置为 `interrupted` 并锁定新任务，须人工核对后调用 `jobs.acknowledge`（或旧入口 `studio_api.py acknowledge <UUID>`）解锁。
- **代理标识**：返回中的 `server` 字段标识前端服务（直连为 `robopi-tui`，由 `rp_server` 代理时通过 `RP_TUI_SERVER` 注入 `rp_server`）。

旧版 Studio API v1 兼容命令（仅保留给旧客户端）：

```bash
python3 ${ROBOOS_PREFIX:-/opt/roboparty}/lib/robopi-tui/loader/studio_api.py capabilities
python3 ${ROBOOS_PREFIX:-/opt/roboparty}/lib/robopi-tui/loader/studio_api.py snapshot
python3 ${ROBOOS_PREFIX:-/opt/roboparty}/lib/robopi-tui/loader/studio_api.py start pipeline --request-id <UUID>
python3 ${ROBOOS_PREFIX:-/opt/roboparty}/lib/robopi-tui/loader/studio_api.py status <UUID>
python3 ${ROBOOS_PREFIX:-/opt/roboparty}/lib/robopi-tui/loader/studio_api.py active
```

### 3. 报告、验收索引与目录权限

| 路径 | 用途 | 权限策略 |
| --- | --- | --- |
| `/var/lib/robopi-tui/reports/<时间>_<run_id>.json` | 插件执行主报告（含 `tui_version`、插件元数据快照、脱敏参数、`details`、带 UTC 时间戳的日志） | 目录 `0755` / 文件 `0644` 原子写入；禁止符号链接及组/全局写（属主或 root 自动收紧）。 |
| `/var/lib/robopi-tui/reports/calls/` | 调用索引（`--list` 写入失败仅告警不阻断；非 root 在 TUI 中自动加 `--no-save`） | 同上。 |
| `/var/lib/robopi-tui/acceptance/sn-<serial>/` | 按硬件 SN 归档的轻量验收索引（无 SN 时回退 `machine-<machineId>/`） | 目录 `0755` / 文件 `0644` 原子写入；禁止符号链接及组/全局写。 |
| `/var/lib/robopi-tui/studio-jobs/<UUID>/` | 持久任务状态、冻结代码快照与事件日志 | 严格私有 `0700` / `0600`（禁止组/全局访问）。 |
| `/var/lib/robopi-tui/legacy-log-archives/` | 低空间清理时归档的旧 analyze 日志 | 严格私有 `0700`。 |
| `/var/cache/robopi-tui/gpu` | `RP062` Jetson CUDA 向量加法内核缓存（不可写时回退临时目录） | 严格私有 `0700`。 |

专项日志：`RP014` 复位压测另存于 `reports/hpm-reset-stress/<时间>_<8位ID>/`（含 `result.log`、`result.json` 及关键轮次 USB/CAN/lsusb/dmesg 快照）；`RP025` 电机写参另存配置快照与完整脚本日志于 `reports/motor-params/<UUID>/`。`--no-save` 仅关闭执行器归档，不影响插件自身落盘的专项日志。

---

## 高风险操作与安全边界

- **共享维护控制锁（`/dev/shm/roboparty-control.lock`）**：持久维护任务（`apt-upgrade`、`hpm-flash`、`pipeline`）以及 `RP014`、`RP025` 在执行期间持有共享锁，与遵守该锁的运控及其他维护任务互斥；锁被占用时拒绝启动。
- **RP014（HPM 复位与恢复压测，仅 RoboPi2）**：通过 `/sys/class/leds/hpm_reset/brightness`（GPIO4_B5）低电平保持 2 秒、高电平释放，默认 100 次（可选 1–100 次）。运行前须停止运控并满足前置 `RP013`；执行期间暂停 `hpm-sreset.service` 并在结束/取消时尝试恢复。每轮核验 HPM 断开并恢复同序列号、同 USB 端口及 `gs_usb` 的 `can0`–`can3` UP（连续两次稳定）；不发送 CAN 帧，不证明电机通信。
- **RP025（LRO 电机参数批量写入，仅 RoboPi2）**：调用 `scripts/deploy_motorlro_params.py --mode write --config <快照> --parallel`，限定配置中出现的 `can0`–`can3`。TUI 内支持自动查找 `rp1_24dof`、`rp1` 或手填自定义绝对路径（查找范围涵盖 `${ROBOOS_PREFIX:-/opt/roboparty}/share/roboparty_inference/robots` 及常见 `roboparty_deploy` 目录，存在多份不同文件时中止并提示手动指定）。CLI 可使用 `--run RP025 --motor-config /绝对路径/robot.yaml`。需安装 `can-utils`；写入含 `CAN_TIMEOUT=0` 及 Pn 参数，**成功后必须重新给电机上下电**。详见 [scripts/README.md](scripts/README.md)。
- **RP046（X11/Labwc 熄屏）**：X11 模式原子写入/删除 `/etc/X11/xorg.conf.d/10-blanking.conf`；Labwc 模式管理用户与 greeter 的 autostart。
- **安全红线（2026-10-22 can0 事故）**：CAN 波特率/重启修改、电机使能与运动、头部电机查询、CAN/电机发帧压测均保持锁定，**严禁通过插件绕开安全限制**。
- **SKU 出厂流程**：可以先登记 SKU，再安装运控软件。RP059 只读校验，RP085 确认后写入产品身份，两者均不依赖 `robot.yaml`。RP078 只读比对当前组件与 SKU 目录。结构或数量错误返回 FAIL，合法改装或无法核对返回 REVIEW，一致返回 PASS。`force=yes` 只允许覆盖，不绕过校验。
- **板卡限制**：TUI 自动识别板卡，操作员输入 SKU 编码即可。RoboPi2 仅允许 `rp1`、`rp1_24dof`，RDK X5 仅允许 `rpo`。这两类板卡可省略 `skus.json` 中的 `boards`，填写时只能进一步缩小范围。其他受支持的实机板卡如有电机、自由度或活动头部，须由目录维护者预先在 `boards` 中列出。Jetson、OPi5Pro、RoboPi5 的纯算力配置可省略该字段。
- **复测**：批量 RTC 使用 RP063，RP070 单项可调偏差并查看 `hwclock`。RP065 与 RP069 的 `show` 共用只读诊断。RP071 提供对端时需支持 `--bind-dev` 的 iperf3 及相应权限，绑定失败不会改用默认路由重试。RP072 仅识别 GPU，不执行 RP062 的 Jetson CUDA 运算。
- **验收声明**：主机侧单元测试、静态格式校验与 CI 打包成功均不能替代实机与工装验收。

---

## 验证、构建与发布

```bash
# 1. 静态格式与契约校验（不执行插件）
python3 loader/plugin_validator.py
python3 loader/plugin_validator.py --directory loader/examples

# 2. 检查 plugins/STATUS.md 是否与源码同步
python3 loader/generate_plugin_status.py --check

# 3. 运行本地主机侧单元测试（需保留本地 loader/tests/）
python3 -m unittest discover -s loader/tests -v

# 4. 构建并安装 Debian 包（Ubuntu / Debian 环境）
dpkg-buildpackage -us -uc -b
sudo apt install ../robopi-tui_*_all.deb

# 5. 安装后自检
${ROBOOS_PREFIX:-/opt/roboparty}/bin/robopi-tui --version
python3 ${ROBOOS_PREFIX:-/opt/roboparty}/lib/robopi-tui/loader/plugin_validator.py
```

- **本地测试**：`loader/tests/` 使用 Python 标准库 `unittest`（无额外 `pytest` 依赖），仅保存在本地，不纳入 Git 跟踪、不打入 `.deb`。
- **CI / Release**：推送代码触发 `.github/workflows/build-deb.yml` 在 Ubuntu 24.04 runner 上构建 `.deb`；当 `v*` 标签与 `debian/changelog` 版本号一致时自动发布到 GitHub Release。CI 不运行单元测试与插件校验，推送前请在本地完成上述检查。
