# 插件状态清单

此表由 `python3 loader/generate_plugin_status.py --write` 从各插件的 `PLUGIN` 元数据生成。字段及编写规则见 [README.md](README.md)。

当前 **84 项**；生命周期：`testing` 84 项。
各插件的板卡与编写人以各自 `PLUGIN` 字段为准。

`批量=是` 只表示 `batch=True`；`active` 项在 `--run all` 中仍会跳过，必须指定编号。`TUI+C#` 表示两个客户端均可调用。`通用=是` 表示插件不依赖 RoboPi 专有硬件/路径，可在通用 Linux（x86/amd64）上测试；当前 34 项。

| 编号 | 版本 | 分类 | 组件 | 项目 | 生命周期 | 类型 / 安全 | 客户端 | 通用 | 批量 | 前置 | 判据 / 结果边界 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| RP001 | 1.0 | system | bsp | 板卡温度 | testing | test / passive | TUI+C# | 是 | 是 | 无 | 最高可读温区低于 90°C；无可读温区则跳过。 |
| RP002 | 1.2 | system | bsp | 镜像出厂身份 | testing | test / passive | TUI+C# | 否 | 是 | 无 | Armbian 镜像动态核对 `/etc/armbian-image-release`（VENDOR 为 robo-os，兼容旧值 roboparty-os）；Jetson 镜像核对 `/etc/nv_tegra_release`、`/etc/roboos/env` 与设备树型号。 |
| RP003 | 1.1 | network | rpserver | 网络接口清单 | testing | test / passive | TUI+C# | 是 | 是 | 无 | 记录非 loopback 接口的状态、驱动、链路速率与 IPv4 地址，结果待人工复核。 |
| RP004 | 1.0 | system | bsp | RoboParty APT 源 | testing | test / passive | TUI+C# | 是 | 是 | 无 | 已配置 `apt.roboparty.com`，`common/InRelease` 可访问并有 PGP 签名消息头；不单独验证签名。 |
| RP005 | 1.1 | system | bsp | 已安装 RoboParty 包 | testing | test / passive | TUI+C# | 是 | 是 | 无 | 列出 `roboparty-*`、`robopi-*` 包及其版本；`roboparty-base` 缺失为 fail；核心包（base/motors/inference/rp-server/deploy/start/description/tui）缺失为 needs_review。 |
| RP006 | 1.1 | system | bsp | APT 更新与升级 | testing | test / active | TUI | 是 | 是 | 无 | 板端持久任务完成普通升级，并对比 base/bms/analyze/addon/TUI 五个包的源版本与实际版本。 |
| RP007 | 1.0 | interfaces | motor/bsp | CAN 接口清单 | testing | test / passive | TUI+C# | 否 | 是 | 无 | 记录 `canN` 状态，待人工复核；不发送 CAN 帧。 |
| RP008 | 1.1 | interfaces | imu/bsp | HiPNUC udev 规则 | testing | test / passive | TUI+C# | 否 | 是 | 无 | `roboparty-base` 拥有并命名 `can_hipnuc` 规则；附带 `roboparty-imu` 版本与 `init_imu.sh` 是否存在。 |
| RP009 | 1.0 | interfaces | imu | HiPNUC CAN 波特率 | testing | test / query | TUI+C# | 否 | 是 | RP008 | 主机 `can_hipnuc` 为 1 Mb/s，寄存器 `0x009A` 表示设备也为 1 Mb/s。 |
| RP010 | 1.0 | interfaces | imu | HiPNUC 固件版本 | testing | test / query | TUI+C# | 否 | 是 | RP009 | 寄存器 `0x0078` 返回非零版本；不比较最低版本。 |
| RP011 | 1.0 | usb | bsp | USB 设备清单 | testing | test / passive | TUI+C# | 是 | 是 | 无 | 记录 USB 设备和枚举速率，结果待人工复核。 |
| RP012 | 1.1 | usb | bsp | USB 3.0 扩展坞与 SuperSpeed 外设 | testing | test / passive | TUI+C# | 否 | 是 | 无 | 外部 Hub（设备类/接口类 `09`）速率至少 5000 Mb/s；同时记录所有握手 SuperSpeed (≥5000 Mb/s) 的外部 USB 外设。 |
| RP013 | 1.2 | usb | motor/bsp | GSUSB USB-CAN 接口 | testing | test / passive | TUI+C# | 否 | 是 | 无 | 任一 USB 设备绑定 `gs_usb` 且出现 CAN 网络接口；不绑定具体 VID/PID，不验证 CAN 通信。 |
| RP014 | 2.0 | motor | motor/bsp | HPM 复位与 USB 恢复压力测试 | testing | test / active | TUI | 否 | 否 | RP013 | 仅 RoboPi2；默认 100 次 GPIO4_B5 低电平复位、高电平释放，每轮 HPM 必须断开并恢复原 USB 身份及 gs_usb 的 can0-can3 UP，无新增内核严重错误；不验证 CAN 收发或电机通信。 |
| RP015 | 1.0 | interfaces | dts/bsp | GPIO 引脚快照 | testing | test / passive | TUI+C# | 否 | 是 | 无 | 记录 GPIO 状态，结果待人工复核。 |
| RP016 | 1.0 | addon | addon | 灯板就绪状态 | testing | test / passive | TUI+C# | 否 | 是 | 无 | WS2812 字符设备与工具齐备仍待人工复核，需要目视确认。 |
| RP017 | 1.1 | addon | addon | RoboPi Addon 就绪状态 | testing | test / passive | TUI+C# | 否 | 是 | 无 | `robopi-addon`、WS2812 设备/工具、`gpiochip0` 和 `gpiochip1` 均存在。 |
| RP018 | 1.0 | addon | addon | Addon LED 目视测试 | testing | test / active | TUI | 否 | 否 | RP017 | 点灯工具成功后仍需目视确认。 |
| RP019 | 1.0 | addon | addon | Addon SIG 双输出测试 | testing | test / active | TUI | 否 | 是 | 无 | 15 秒内检测到 SIG 上升沿后仍需确认物理输出。 |
| RP020 | 1.1 | bms | bms | BMS 端口就绪 | testing | test / passive | TUI+C# | 否 | 是 | 无 | BMS 类型与端口已配置且相应 CAN/串口存在；附带 `roboparty-bms` 版本与 `bms.service` 状态。不证明通信。 |
| RP021 | 1.2 | bms | bms | BMS 服务与实时数据 | testing | test / passive | TUI+C# | 否 | 是 | RP020 | 服务正常运行且未重启，5 秒观察期内有新数据且无失败；附带 `roboparty-bms` 版本与 `bms_ota.service` 状态。 |
| RP022 | 1.0 | bms | bms | BMS 固件版本 | testing | test / passive | TUI+C# | 否 | 是 | RP021 | 按 `BMS_TYPE` 读到非零固件/硬件版本；不比较目标版本。 |
| RP023 | 1.0 | bms | bms | BMS 重启与通信 | testing | test / active | TUI | 否 | 是 | RP020 | 重启服务成功，10 秒后满足 RP021 的实时数据判据。 |
| RP024 | 1.1 | motor | motor/bsp | HPM EtherCANFD 刷写 | testing | test / active | TUI | 否 | 是 | RP001 | 板端安装 analyze、选择包内固件并刷写，正常 USB 连续两次出现且 HPM 的 can0–can3 全部识别；不验证 Flash 字节或电机通信。 |
| RP025 | 2.2 | motor | motor | can0-can3 LRO 电机参数批量写入 | testing | test / active | TUI | 否 | 否 | RP001 | 按实际 robot.yaml 调用运控脚本并行写入 can0-can3 上的 LRO 电机并读回；包含 CAN_TIMEOUT=0 与 Pn 参数，成功后需电机重新上下电。 |
| RP026 | 1.0 | network | rpserver/bsp | 指定接口 Ping | testing | test / query | TUI+C# | 是 | 否 | 无 | 选定接口和目标，5 次 Ping；不修改网络。 |
| RP027 | 1.1 | interfaces | rpserver/bsp | ADB gadget 状态 | testing | test / passive | TUI+C# | 否 | 是 | 无 | adbd 已安装并运行、UDC 已 configured；adbd 未安装时跳过。 |
| RP028 | 1.0 | interfaces | rpserver/bsp | ADB gadget 控制 | testing | action / active | TUI | 否 | 否 | 无 | 明确选择启停；可能断开 ADB。 |
| RP029 | 1.0 | serial | bsp | 串口清单 | testing | test / passive | TUI+C# | 是 | 是 | 无 | 仅列设备节点，不打开串口。 |
| RP030 | 1.0 | serial | bsp | 串口 getty | testing | action / active | TUI | 否 | 否 | 无 | 明确选择端口和启停。 |
| RP031 | 1.0 | serial | bsp | 串口收发/回环/互测 | testing | test / active | TUI | 否 | 否 | 无 | 有界读写并恢复 termios，禁止内核控制台端口。 |
| RP032 | 1.0 | serial | bsp | RS485 收发 | testing | test / active | TUI | 否 | 否 | 无 | 有界收发，可指定收发方向 GPIO。 |
| RP033 | 1.1 | display | bsp | DRM 连接与模式 | testing | test / passive | TUI+C# | 是 | 是 | 无 | 只读连接状态与支持的分辨率；Jetson 平台上若无 DRM 接口则检查 nv-load-display-modules.service 状态以定位根因。 |
| RP034 | 1.0 | system | bsp | 板卡序列号 | testing | test / passive | TUI+C# | 否 | 是 | 无 | 只读设备树或 CPU 信息。 |
| RP035 | 1.1 | network | rpserver/bsp | SSH 服务 | testing | action / active | TUI | 是 | 否 | 无 | 启停 `ssh.service`；附带 `openssh-server` 版本。 |
| RP036 | 1.1 | network | rpserver/bsp | VNC 服务 | testing | action / active | TUI | 是 | 否 | 无 | 在已安装的 VNC 服务中选择并启停；附带 wayvnc/x11vnc/tigervnc/realvnc 的安装版本。 |
| RP037 | 1.0 | system | bsp | 启动目标 | testing | action / active | TUI | 否 | 否 | 无 | 选择终端或桌面，重启后生效。 |
| RP038 | 1.0 | system | bsp | 主机名 | testing | action / active | TUI | 是 | 否 | 无 | 使用 hostnamectl。 |
| RP039 | 1.0 | system | bsp | 时区 | testing | action / active | TUI | 是 | 否 | 无 | 验证 zoneinfo 路径后设置。 |
| RP040 | 1.0 | system | bsp | CPU 调频策略 | testing | action / active | TUI | 是 | 否 | 无 | 查询或设置 governor/频率范围。 |
| RP041 | 1.0 | interfaces | dts/bsp | 设备树 Overlay | testing | action / active | TUI | 否 | 否 | 无 | 只允许已安装的 DTBO 名称。 |
| RP042 | 1.0 | network | rpserver/bsp | Wi-Fi 连接 | testing | action / active | TUI | 是 | 否 | 无 | NetworkManager 密钥文件以 0600 写入；连接可能中断。 |
| RP043 | 1.0 | system | bsp | 本地用户密码 | testing | action / active | TUI | 是 | 否 | 无 | 密码经 stdin 传给 chpasswd，不写报告。 |
| RP044 | 1.0 | system | bsp | 自动登录 | testing | action / active | TUI | 是 | 否 | 无 | 控制终端或 LightDM 自动登录。 |
| RP045 | 1.0 | system | bsp | 区域设置 | testing | action / active | TUI | 是 | 否 | 无 | 仅接受 SUPPORTED 中的 locale。 |
| RP046 | 1.0 | display | bsp | X11/Labwc 熄屏 | testing | action / active | TUI | 是 | 否 | 无 | X11 配置文本内嵌；Labwc 管理用户与 greeter 的 autostart。 |
| RP047 | 1.0 | network | rpserver/bsp | Wi-Fi 省电 | testing | action / active | TUI | 是 | 否 | 无 | 修改 NetworkManager 配置并重新加载。 |
| RP048 | 1.0 | network | rpserver/bsp | 链路本地回退 | testing | action / active | TUI | 是 | 否 | 无 | 修改 NetworkManager 配置并重新加载。 |
| RP049 | 1.0 | system | bsp | journald 存储 | testing | action / active | TUI | 是 | 否 | 无 | 写入独立 drop-in 并重启服务。 |
| RP050 | 1.0 | network | rpserver/bsp | 代理 | testing | action / active | TUI | 是 | 否 | 无 | 配置 shell 和 APT 代理；不记录地址值。 |
| RP051 | 1.0 | network | rpserver/bsp | 可预测网卡名 | testing | action / active | TUI | 是 | 否 | 无 | 设置 systemd link 掩码，重启后生效。 |
| RP052 | 1.0 | system | bsp | sudo 密码策略 | testing | action / active | TUI | 是 | 否 | 无 | 仅针对明确选择的本地用户，先经 visudo 校验。 |
| RP053 | 1.0 | system | bsp | 更新 RoboPi TUI | testing | action / active | TUI | 是 | 否 | 无 | APT 刷新并安装 robopi-tui。 |
| RP054 | 1.0 | system | bsp | 根目录 Overlay | testing | action / active | TUI | 是 | 否 | 无 | 使用 overlayroot.local.conf，重建 initramfs 后需重启。 |
| RP055 | 1.0 | system | bsp | 启动分区写保护 | testing | action / active | TUI | 否 | 否 | 无 | 修改现有 fstab 挂载选项，重启后生效。 |
| RP056 | 1.2 | motor | motor | 电机错误快照 | testing | test / query | TUI+C# | 否 | 否 | 无 | 逐台读取反馈错误码与状态；无反馈标记 needs_review；附带 `roboparty-motors` 版本与 `motors_py` 路径。不使能、不发送 CAN 帧。 |
| RP058 | 1.0 | system | bsp | 整机软件 SN | testing | test / passive | TUI+C# | 是 | 否 | 无 | 读取二维码/标签写入的 /etc/roboparty/robot-sn（至少 16 字符），派生 key_id 但不输出密钥；SN 缺失或过短时 needs_review。 |
| RP059 | 2.3 | system | bsp | SKU JSON 校验 | testing | test / query | TUI+C# | 否 | 否 | 无 | 读取私有 skus.json，校验所选 SKU 的结构、字段完整性、产品合法性和声明的板卡；只读，不写 /etc 或 /boot，结果不输出任何型号。目录未安装为 needs_review。 |
| RP060 | 1.1 | system | bsp | Systemd 失败服务检查 | testing | test / passive | TUI+C# | 是 | 是 | 无 | 执行 `systemctl --failed` 无失败服务则通过；同时记录 deb 安装的 RoboParty 服务（bms/rp-server/rp-btwifi/rp-joy-bridge/robopi-*）Load/Active/Enabled 状态。 |
| RP061 | 1.0 | system | bsp | PCIe 设备与驱动绑定 | testing | test / passive | TUI+C# | 是 | 是 | 无 | 扫描 `/sys/bus/pci/devices`，所有非桥接 PCIe 终端设备均应成功绑定内核驱动。 |
| RP062 | 1.2 | ai | inference | Jetson GPU / CUDA / TensorRT 检测 | testing | test / passive | TUI+C# | 否 | 是 | 无 | 确认 `/dev/nvhost-gpu` 存在、CUDA 可枚举设备并完成 16M float 向量加法的真实 GPU Kernel 计算校验（H2D -> vec_add -> D2H），同时记录 nvcc、trtexec 与 nvidia_drm 状态。 |
| RP063 | 1.1 | system | bsp | RTC 实时时钟与掉电保持 | testing | test / passive | TUI+C# | 是 | 是 | 无 | 读取 `/sys/class/rtc/rtc0` 与开机 `dmesg` 的 `hctosys` 记录，确认当前及开机时的 RTC 年份均 >= 2024（未回退到 1970，防止被联网 NTP 回写掩盖）且与系统时间偏差在 300 秒以内。 |
| RP064 | 1.0 | network | rpserver/bsp | Wi-Fi 只读诊断 | testing | test / passive | TUI+C# | 是 | 是 | 无 | 检查无线网卡接口、驱动加载、rfkill 软硬开关状态及周边可见 AP 列表。 |
| RP065 | 1.0 | network | rpserver/bsp | 蓝牙控制器只读诊断 | testing | test / passive | TUI+C# | 是 | 是 | 无 | 检查 `/sys/class/bluetooth/hci*`、rfkill 开关与控制器上电状态。 |
| RP066 | 1.0 | interfaces | dts/motor | Jetson CAN 引脚复用只读核查 | testing | test / passive | TUI+C# | 否 | 是 | 无 | 只读检查 `/sys/kernel/debug/pinctrl/*/pinmux-pins` 中 can0/can1 引脚复用功能，不发送任何 CAN 帧、不修改波特率。 |
| RP067 | 1.1 | system | bsp | 系统基础资源快照 | testing | test / passive | TUI+C# | 是 | 是 | 无 | 采集平台、设备树型号、内核、OS、CPU、内存、根分区，以及 deb 安装的 RoboParty 包版本、服务状态和关键文件（setup.bash、start_robot.sh、rp_server 模块等）。 |
| RP068 | 1.2 | ai | inference | NPU 模型加载与单帧推理 | testing | test / query | TUI+C# | 否 | 是 | 无 | RDK X5 用 hobot_dnn/hbm_runtime 加载 .bin 并推理；RK3588 用 rknnlite 加载 .rknn 并推理；A733 用 VIPLite vpm_run 跑 .nb；Orin NX 用 trtexec 加载 .engine。加载或推理失败为 fail，找不到模型为 skip，运行时缺少推理 API 为 needs_review。 |
| RP069 | 1.0 | network | rpserver/bsp | 蓝牙适配器与扫描/配对 | testing | test / active | TUI | 否 | 是 | 无 | show 要求控制器存在且 Powered=yes；scan 在指定秒数内列出对端；pair 需要真实对端 MAC 并返回 Pairing successful。 |
| RP070 | 1.0 | system | bsp | RTC 时间与偏差 | testing | test / query | TUI+C# | 否 | 是 | 无 | rtc0 存在且可读；RTC 与系统时间偏差在允许值内为 pass。断电走时校验：记录本次时间，断电数分钟后复测，偏差应保持在同一量级。 |
| RP071 | 1.0 | network | rpserver/bsp | 有线网卡链路与吞吐 | testing | test / query | TUI+C# | 否 | 是 | 无 | ethtool 报 Link detected: yes 且能读到 Speed/Duplex；提供 peer 时 iperf3 客户端须成功完成并给出吞吐。 |
| RP072 | 1.0 | ai | inference | GPU 设备与渲染器 | testing | test / query | TUI+C# | 否 | 是 | 无 | 列出 DRM 节点并读到驱动/渲染器；NVIDIA 用 nvidia-smi，其它 SoC 用 es2_info 或 glxinfo。设备存在但读不到渲染器为 needs_review。 |
| RP073 | 1.2 | imu | imu | 组装配置：IMU 型号 | testing | action / active | TUI | 否 | 否 | 无 | 把输入的 IMU 型号写入 components.imu；留空或 NONE 写入 null（未装 IMU）。不依赖 /opt 下的 robot.yaml。 |
| RP074 | 1.2 | bms | bms | 组装配置：BMS 型号 | testing | action / active | TUI | 否 | 否 | 无 | 把输入的 BMS 型号写入 components.bms；留空或 NONE 写入 null（未装 BMS）。 |
| RP075 | 1.1 | motor | motor | 组装配置：电机型号 | testing | action / active | TUI | 否 | 否 | 无 | 按总线写入 components.motor.buses/models；两组都留空写入 null（无电机）。型号为自由文本，数量与总线数一致。 |
| RP076 | 1.0 | motor | motor/bsp | 组装配置：自由度 | testing | action / active | TUI | 否 | 否 | 无 | 把每臂自由度写入 components.dof.arms 并更新总 dof；留空写入 null（无机械臂）。每个值 1–12。 |
| RP077 | 1.2 | motor | motor | 组装配置：末端执行器 | testing | action / active | TUI | 否 | 否 | 无 | 把末端执行器型号与数量（自由文本）写入 components.end_effector；留空写入 null（无末端），NONE 时数量写 0，其余型号数量 1–4。 |
| RP078 | 1.8 | motor | motor/bsp | 组装配置一致性 | testing | test / query | TUI+C# | 否 | 否 | 无 | 校验 product.json 的 components：IMU/BMS/末端执行器/相机/雷达/通信板/头部型号非空（NONE 表示未安装），电机型号与总线数一致，自由度总和与总 dof、电机数一致，麦克风与其它传感器字段有效，SKU 非空；IMU/电机/BMS/自由度/末端/相机/雷达/通信板/麦克风/其它传感器均可为 null（Orin NX 算力/交互形态）；同时存在时才校验数量一致性；若 SKU 命中私有目录，components 必须与目录一致；不读取 /opt 的 robot.yaml；结果只给组件名，不输出型号。 |
| RP079 | 1.2 | interfaces | bsp | 组装配置：相机型号 | testing | action / active | TUI | 否 | 否 | 无 | 把输入的相机型号写入 components.camera；留空或 NONE 写入 null。 |
| RP080 | 1.2 | interfaces | bsp | 组装配置：雷达型号 | testing | action / active | TUI | 否 | 否 | 无 | 把输入的雷达型号写入 components.lidar；留空或 NONE 写入 null。 |
| RP081 | 1.2 | interfaces | bsp | 组装配置：麦克风 | testing | action / active | TUI | 否 | 否 | 无 | 把麦克风型号或接口（自由文本）写入 components.microphone；留空写入 null（未安装）。 |
| RP082 | 1.0 | interfaces | bsp | 组装配置：其它传感器 | testing | action / active | TUI | 否 | 否 | 无 | 把 type:model 列表写入 components.sensors；留空写入 null（未安装）。每项 type/model 非空。 |
| RP083 | 1.2 | system | bsp | SKU 目录校验 | testing | test / query | TUI+C# | 否 | 否 | 无 | 读取私有 skus.json，校验 schema、SKU 唯一性、板卡/产品、DOF/电机/组件字段；只报告问题数量，不输出 SKU 编码或任何型号。目录未安装为 needs_review。 |
| RP084 | 1.2 | interfaces | bsp | 组装配置：通信板 | testing | action / active | TUI | 否 | 否 | 无 | 把输入的 EtherCAT-to-CANFD 通信板型号写入 components.comm_board；留空或 NONE 写入 null。 |
| RP085 | 1.3 | system | bsp | 应用 SKU（写产品身份） | testing | action / active | TUI | 否 | 否 | 无 | 校验所选 SKU 后写 /etc/roboparty/product.json 和 /boot/config/product.json，包含 product/profile/dof/capabilities/components/factory_id；已有出厂身份默认拒绝覆盖；结果不输出型号。 |

生命周期描述的是插件验收状态，不是单次运行结果。`testing` 不会因一次 `pass` 自动变成 `official`；`deprecated` 可列出但不能执行。需要人工判断的项目返回 `needs_review`，不等于通过。现有项目尚未完成所有声明板卡的实机验收。
