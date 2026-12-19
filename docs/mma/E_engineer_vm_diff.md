# E 任务：工程实现差异分析（只读）—— 为什么 Win7 客机 8ms 回 0x55，宿主机 Win11 两路全超时

- 日期：2026-12-19（UTC+8）
- 设备：HUAWEI nova 4 / VCE-AL00（Kirin 970 / hi3660），黑砖，枚举 `12D1:3609`（USB SER，FullSpeed，接口 FF/FF/FF，Bulk 0x01 OUT / 0x81 IN，64B）。
- 同一帧 HEAD：`FE 00 FF 01 00022000 00022000 85CD`（14B）。
- 只读边界：本次仅读文件 / 读日志 / 只读 PnP 与 VBoxManage 查询；未向设备发任何 USB 流量，未改驱动、未改 VBox 配置、未执行 usbattach/usbdetach、未碰手机。

---

## 0. 两侧现象基线（已核对）

| 路径 | 驱动 / 绑定 | 观测结果 | 证据 |
|---|---|---|---|
| VM 客机 Win7 x64（VBox 7.2.24） | hw_usbvcom，COM3，115200 8N1，DTR/RTS 高，单次 Write | 2–21 ms 回 `0x55`；物理拔插后 `HEAD_AFTER_PHYSREPLUG => 55 ms=8`；CRC 错帧 1500ms 静默 | `win7_vm\plan\guest_out.txt`（行 562–609） |
| 宿主机 Win11 原生串口 | hw_usbvcom 2.0.5.0 / COM3 | `WriteFile` 全部超时；驱动当时报 `CM_PROB_DRIVER_FAILED_LOAD` | `install_log.txt`（行 19–23）；`mma\D_next_steps_eval.md` §0-2 |
| 宿主机 WinUSB（Zadig 改绑） | WinUSB，`WinUsb_Initialize`/`ResetPipe` OK | CDC 标准控制请求 STALL；`WritePipe(0x01,14B)` IO pending 3s 超时、written=0；`ReadPipe(0x81)` 超时；pyusb/libusb `set_configuration`/`claim_interface` 返回 NOT_SUPPORTED | `plan\usb_winusb_init.py`、`plan\usb_probe.py`；`mma\C_open_impl_research.md` §5 |

---

## 1. 两版驱动文件比对（任务 1）

### 1.1 本地拿到的四份 `hw_usbvcom.sys` 字节级一致

| 来源 | 大小 | 修改时间 | SHA256 |
|---|---|---|---|
| 仓库 `hw_usbvcom_driver\hw_usbvcom.sys` | 223,232 B | 2014/9/9 0:07:54 | `568f5be4931299c6accd13178441d107c8ad96bbf77ce242cb53438cfdcd56d7` |
| 主机已安装 `C:\Windows\System32\DRIVERS\hw_usbvcom.sys` | 223,232 B | 2014/9/9 0:07:54 | 同上 `568f5be4…d56d7`（逐字节相同） |
| ISO 内 `huawei_driver.iso`（7z 解包） | 223,232 B | — | 同上 |
| 官方 2.01.00.00 包 `driver_src\asc_driver_handset.7z` 内 `Driver\X64\hw_usbvcom.sys` | 223,232 B | 2014/9/9 0:07:54 | 同上 |

- 仓库驱动目录同时含 `hw_usbvcom.cat`（35,828 B）+ `hw_usbvcom.inf`（2,629 B）+ sys；目录内**没有第二份 X64 构建**。
- 官方包内另有 X86 版 `hw_usbvcom.sys`（197,120 B，SHA256 `0429d37d3536d32539e4a5df92d1385d7125cec3182c6b3209428c9c2ff640b4`），与本机 x64 环境无关；同包还带 `usbser.sys`、`qu_usb_serial.sys`、WdfCoInstaller / winusbcoinstaller2，即厂商安装器本身可绑多种备选栈。

### 1.2 PE 静态信息（对仓库 sys 解析）

- 机器类型：`0x8664`（AMD64，PE32+），8 个节（.text/.rdata/.data/.pdata/PAGE/INIT/.rsrc/.reloc）。
- PDB 路径字符串：`f:\temp_code\handsetproductline\usbvcom\objfre_wlh_amd64\amd64\ewusbmdm.pdb`（Qualcomm 系 ewusbmdm 派生）。
- 引用 DLL：`ntoskrnl.exe`、`USBD.SYS`、`WMILIB.SYS`（导入表按 ILT 粗扫，函数级可能不全）。
- 内部版本串 `2.0.6.725` 位于 `.text`，文件偏移 `0x25f70`，紧邻横幅串 `Version: %-10s`；不是版本资源块里的字段（该 sys 无 VS_VERSIONINFO 版本资源，`Get-FileVersionInfo` 取不到值）。
- 字符串可见的驱动私有逻辑：接口筛选 `_SelectInterfaces`、pipe 复位（ResetIN/OUT/Int）、selective suspend、写超时 DPC、流控 off/on 时的 0-len 重发、`CDC_SetInterfaceIdle` 等——即线态/会话初始化是驱动私有流程，不走标准 CDC 控制通道。

### 1.3 “2.0.5.0” 与 “2.0.6.725” 不是两个驱动版本

- **主机侧 `2.0.5.0`**：来自 INF 的 `DriverVer=12/05/2014,2.00.05.00`，`pnputil /enum-drivers` 读的是 INF（oem304.inf，Signer: Microsoft Windows Hardware Compatibility Publisher）。
- **客机侧 `2.0.6.725`**：来自 sys `.text` 内部构建串，客机 WMI 取到该串（`guest_out.txt` 行 583：`DRV | HUAWEI USB COM 1.0 | HUAWEI Incorporated | 2.0.6.725 | oem2.inf | …`）。
- 结论：**本机不存在“新旧两版 sys”**；两侧跑的是同一份 223,232B 二进制，版本号差异只是显示来源不同（INF DriverVer vs PE 内部串）。客机 INF 同为 2.00.05.00（`guest_out.txt` 行 602–603：E:\ 下 inf 2629 / sys 223232）。
- 未能核实：客机 `System32\DRIVERS\` 下实际落地 sys 的哈希（客机探针行 604 `DRIVERSYS | | |` 为空）；需回 VM 按 §4-V1 核对。

### 1.4 主机 vcom 为什么没起来（旁证）

- `install_log.txt`：主机装 oem304.inf 后设备即 `CM_PROB_DRIVER_FAILED_LOAD`（Problem 27），COM3 是未加载成功的死口，后续 `WriteFile` 全超时与“驱动未加载”一致。
- 候选原因（未逐一证实）：2014 年旧版 legacy 驱动在 Win11 10.0.26300 + Secure Boot Enabled 下被 CI/签名策略挡住；本机 Memory Integrity 已关（VBox.log 头部 `Core Isolation (Memory Integrity): DISABLED`）。该问题只影响主机 vcom 路径，不影响客机。

---

## 2. VirtualBox USB 栈分析（任务 2）

### 2.1 配置（`.vbox` 与 showvminfo）

- 控制器：**OHCI + EHCI，xHCI 关闭**；NIC NAT；2 CPU / 2048MB；芯片组 piix3。
- 过滤器：`12d1:3609`（active）、`18d1:d00d`（active）；当前 `Currently attached USB devices: <none>`。
- 主机侧 USB 控制器：仅 **Intel USB 3.20 eXtensible Host Controller（PCI 8086:7A60）**，无遗留 OHCI/EHCI 主机控制器；设备在主机上走 xHCI，被 VM 捕获后由 VBox 主机代理（VBoxUSB）接管。
- Guest Additions：`Additions run level: 0`、`Guest Facilities: <none>`——客机内 GA 服务未运行；UART 1–4 全部 disabled。

### 2.2 日志证据（`Logs\VBox.log`、`VBox.log.1`）

- 设备枚举为 **FullSpeed**，挂在 **RootHub#1（OHCI 伴侣根 hub）port 1**：`VUSB: Attached '…[proxy 12d1:3609]' to port 1 on RootHub#1 (FullSpeed)`。
- 日志内有多轮 detach/attach 与 `OHCI: USB Suspended/Operational`、`EHCI: … Suspended/Operational` 状态切换（多次人工/软件重分配）。
- **默认日志里没有任何逐 URB 完成状态、NAK、URB 超时、pipe reset 报错行**；VBox.log 默认不记录 URB 级传输结果，现有日志无法证明“OHCI 把 14B 拆包/补 ZLP”或“FS bulk 在 xHCI 上超时”。
- `.vbox` 与 `.vbox-prev` 仅差一条 GuestProperty 和 fastboot 过滤器，控制器配置未变过。

### 2.3 分包 / ZLP / 全速 bulk 的判断

- 14B < 64B（FullSpeed bulk 最大包长），短包即传输结束，**USB 规范下不需要 ZLP**；不存在“VBox 对 14B 补 ZLP 或拆成多包”的必要条件（与 `mma\C_open_impl_research.md` §5-4 一致）。
- VBox 转发模型：客机 OHCI/EHCI 把一个 guest URB 交给主机代理，主机 xHCI 完成全速事务；短 bulk 由控制器按规范收尾。本地日志未观测到仿真层丢包/错包的记录。

### 2.4 已知 VBox USB 缺陷（背景风险，非本次已现症状）

| Ticket | 现象 | 与本机对照 |
|---|---|---|
| #20725 | OHCI 偶发把 URB 漏发给主机，发送卡住直到超时（USB 1.1 设备） | 客机本次 Write 8ms 即回，未现卡住；若以后客机写阻塞再查 |
| #15553 | OHCI 用一段时间后写/tcdrain 永久挂起，重分配 USB 可恢复 | 同上，背景风险 |
| #7462 | 客机 >1 CPU 时 USB 设备可能不可用 | 本机 VM 配 **2 CPU**，属该 ticket 条件；可作“1 CPU 诊断”备选 |
| #18176 | 高 I/O 下 USB reset/挂起（Linux 代理为主） | 本机低速率短帧，不典型 |

### 2.5 可行的 URB 抓包/调试手段（仅备忘，本次未执行）

VBox 可输出 Wireshark 兼容的 USB 抓包：

1. 单设备级（设备需在未挂 VM 状态下 attach 时一起抓）：
   `VBoxManage controlvm Win7-Huawei usbattach 12d1:3609 --capturefile <路径>\usb.pcap`
2. 根 hub 级（VM 关机时写 ExtraData，设备走 OHCI）：
   `VBoxManage setextradata Win7-Huawei VBoxInternal/Devices/usb-ohci/0/LUN#0/Config/CaptureFilename <路径>\usb.pcap`
3. 抓包后可在 Wireshark 看真实 URB 长度、端点、状态与超时；默认 `VBox.log` 不含这些。

> 以上命令会改 VM 配置/状态，按本次只读约束**未执行**；留作回 VM 验证阶段的可选手段。

---

## 3. 客机侧通道现状与复用方式（任务 3）

### 3.1 现有通道（来自 `plan\` 脚本与日志）

- **TCP 推送（4599）**：主机 `guest_channel.ps1` 起 `TcpListener` 4599，客机 agent 把结果推回追加到 `guest_out.txt`；日志 `guest_channel_log.txt`。
- **HTTP 轮询（4600）**：主机 `guest_http.ps1` 起 4600，serve 目录脚本按文件名提供；客机 `serve\agent.ps1` / `admin.ps1` 循环 `DownloadString http://10.0.2.2:4600/act.txt`，`Invoke-Expression` 后把结果推 4599。
- **当前状态**：4599/4600 端口**已无监听**（守护进程已退）；最后一条客机回执时间 10:13:22（`guest_out.txt` 行 606–610）；`serve\act.txt` 现在只剩 12D1 探测串。
- **不可用通道**：`VBoxManage guestcontrol`——GA 未运行（facilities none）；UART 日志——UART 全关；共享文件夹——未配置。

### 3.2 复用步骤（回 VM 后，只读探测）

1. 主机先起 4599 监听（`guest_channel.ps1`）与 4600 HTTP（`guest_http.ps1`，serve 目录放待执行 ps1）；
2. 客机内运行 agent 循环（`serve\agent.ps1`，需要管理员时 `admin.ps1`）；
3. 改 `serve\act.txt` 投放只读探测脚本，结果自动回 `guest_out.txt`。

### 3.3 回 VM 后可立刻做的 2~3 个客机内验证

**V1 · 驱动身份落地核对（只读）**
- 取 COM3 对应设备的服务名、INF 名、WMI 版本；读 `C:\Windows\System32\DRIVERS\hw_usbvcom.sys` 的大小、SHA256、内部串 `2.0.6.725`，与主机哈希 `568f5be4…d56d7` 比对；确认客机实际加载的就是 ISO/主机同一份二进制，排除客机装了另一构建。

**V2 · 基线帧复测（只发已验证过的 14B HEAD，不发数据帧）**
- 开 COM3：115200 8N1、DTR/RTS 拉高、单次 Write 14B；记录应答字节与耗时，对照基线 2–21ms 回 `0x55`；再拉线态低一次（按 B 结论预期静默）。每次只改一个变量。

**V3 · 描述符/端点核对或 URB 抓包**
- 客机侧取设备描述符复核：接口 FF/FF/FF、端点 0x01 OUT / 0x81 IN Bulk 64B；必要时按 §2.5 开 VBox USB capture，在 Wireshark 核对真实 URB 长度与完成状态。
- 可选诊断（需先确认改配置）：客机 CPU 降到 1 颗复测，对照 ticket #7462。

---

## 4. 根因排序（任务 4）

### R1 · 主机侧驱动/绑定栈与设备桥接契约不匹配 —— 解释主机两路失败，优先级最高

- **vcom 串口路径**：主机 vcom 未成功加载（`CM_PROB_DRIVER_FAILED_LOAD`），COM3 是死口，`WriteFile` 全超时。
- **WinUSB 路径**：通用 WinUSB 不执行 vcom 驱动的私有初始化/线态门控（DTR/RTS 线态、私有 control、pipe 复位与流控；见 §1.2 字符串）。桥接侧 OUT 端点在门控未开时持续 NAK → `WritePipe` pending 3s、written=0；IN 无数据 → `ReadPipe` 超时。客机同帧能 8ms 应答，说明物理链路与桥接本身能回包。
- `libusb`/`pyusb` NOT_SUPPORTED：接口仍被内核驱动持有，属绑定层问题（`C_open_impl_research.md` §5-1），不是协议握手缺失。
- 旁证：所有开源实现 3609 阶段都走串口驱动，raw bulk 路径无先例（C §1、§5-2）。

### R2 · 设备侧状态（芯片未真正进入 BootROM 下载态）—— 解释 `0x55` 泛化拒绝，不解释主机挂起

- 未拆机、未短接 testpoint；枚举 `12D1:3609` 可能只是另一路恢复/串口枚举。两条独立链路（MRT、探针）都卡首帧；`0x55` 是泛化拒绝位型（`~0xAA`，非标准 NACK `0x15`）。
- 注意独立性：即使主机栈修通，帧仍可能被拒；主机传输层挂起与 `0x55` 是两个问题（`B_protocol_analysis.md` §0-3）。

### R3 · 协议侧（帧/CRC/type/addr 变体）—— 优先级较低

- 客机已扫 type 0..255、addr、len、start 帧等变体，全 `0x55`；CRC 错帧走 1500ms 静默而非 `0x55`，说明 970 先验 CRC、`0x55` 是后段拒绝。具体卡在 seq/长度/type/地址哪一项，缺 970 BROM 反汇编，离线不可定位。

### R4 · VBox USB 仿真 —— 本次观测路径上最低

- 客机 Write 已在 8ms 拿到应答，OHCI 转发在观测路径上是通的；日志无 URB 错误记录。#20725/#15553/#7462/#18176 为背景风险，仅当客机后续出现写阻塞、掉线、枚举异常时再排查。

---

## 5. “回 VM 复测是否还回 0x55” 的判据与分支

前置：VM 抓到设备、客机 COM3 状态 OK（对照 `guest_out.txt` 行 582/593/608）。

| 复测结果 | 判读 | 后续分支 |
|---|---|---|
| HEAD 回 `0x55`，2–21ms | 基线复现；链路/桥接仍应答，设备行为与之前一致 | 主机栈不再投入；按 `D_next_steps_eval.md` 第 2/3 步走设备态/协议侧 |
| 回 `0xAA` / `0x07` 或新应答 | 会话/设备状态变了 | 暂停升级路线，回喂协议根因子任务 |
| 静默 / 枚举丢失 / COM3 报错 | 通道或物理连接变化 | 先查线、口、供电、VBox 捕获、客机驱动重载；再跑 V1 |
| 客机写本身阻塞/超时（OHCI ticket 症状） | VBox OHCI 仿真风险 | 重分配 USB；必要时 1 CPU 诊断；开 §2.5 USB capture |

---

## 6. 证据位置索引

- 驱动/安装：`hw_usbvcom_driver\hw_usbvcom.inf`（DriverVer 2.00.05.00）、`.sys`、`.cat`；`install_log.txt`（CM_PROB_DRIVER_FAILED_LOAD）；`driver_src\asc_driver_handset.7z`（官方 2.01.00.00 包内 X64/X86 sys）。
- 客机回执：`win7_vm\plan\guest_out.txt`（COM3、55/ms、DRV 版本行、物理拔插复测）；`guest_channel_log.txt` / `guest_http_log.txt`（守护进程最后活动）。
- 通道脚本：`plan\guest_channel.ps1`（4599）、`plan\guest_http.ps1`（4600）、`plan\serve\agent.ps1`、`admin.ps1`、`p.ps1`、`act.txt`。
- VM 配置/日志：`win7_vm\vms\Win7-Huawei\Win7-Huawei.vbox`；`Logs\VBox.log`、`VBox.log.1`；`VBoxManage showvminfo`（GA level 0、当前无 attached 设备）。
- 主机 PnP（只读查询）：当前 `USB SER` / Class USBDevice / Service WinUSB / `USB\VID_12D1&PID_3609\5&26DB06CC&0&13`；主机控制器 Intel 8086:7A60 xHCI；驱动库 oem304.inf（hw_usbvcom 2.0.5.0）、libwdi WinUSB（GUID `{88bae032-5a81-49f0-bc3d-a4ff138216d6}`）、oem310 vboxsup.inf。
- 交叉结论：`mma\B_protocol_analysis.md`（0x55 位型、传输层 vs 协议层）、`mma\C_open_impl_research.md`（端点/绑定归因、raw bulk 无先例）、`mma\D_next_steps_eval.md`（复测判据与推荐顺序）。
- 未核实项：客机落地 sys 哈希；主机 vcom 被 CI/Secure Boot 拦截的具体条目；970 BROM 对 raw bulk 首包是否有未公开会话前置要求（需 BROM 反汇编或真机单变量实测）。
