# C 开放实现调研：HiSilicon IDT / 12D1:3609 的 USB 初始化写法与 WinUSB 写超时

- 调研日期：2026-12-19（UTC+8）
- 范围：只读调研。未向 12D1:3609 发任何 USB 数据，未改驱动、未动 VBox、未碰手机。
- 现场：nova 4（VCE-AL00，Kirin 970/hi3660）黑砖，枚举 `12D1:3609` "USB SER"（HISILICON，FullSpeed），interface 0 FF/FF/FF，端点 0x81 IN Bulk 64B、0x01 OUT Bulk 64B。Win7 客机 COM3 下同帧 8ms 回 `0x55`；宿主机 Win11 hw_usbvcom 2.0.5.0 `WriteFile` 超时；改绑 WinUSB 后 `WinUsb_WritePipe(0x01,14B)` IO pending 3s 超时、written=0；libusb/pyusb `set_configuration`/`claim_interface` 返回 NOT_SUPPORTED。

---

## 1. 核心结论（先看这里）

1. **所有本地开源实现对 3609 IDT 阶段都走串口/VCP**（pyserial、`System.IO.Ports.SerialPort`、Linux ttyUSB），端点对用户态不可见。没有任何一家：在第一次写之前发 vendor/class 控制请求；使用中断端点；对设备做 USB reset。`set_configuration()` / `claim_interface()` / 端点方向扫描只出现在**后续 fastboot 设备（18D1:D00D）**的 libusb 阶段，不在 3609 阶段。
2. **帧传输假设各家一致**：一帧 = 一次串口 write；单数据帧载荷 ≤ `0x400`（1024B）；靠短包结束传输，**不发 ZLP**；每帧读后等单字节 ACK（`0xAA` 为合法）；超时按帧型分级（head 短、data 长、tail 极短）。
3. **现场 libusb NOT_SUPPORTED 是驱动绑定层问题**：接口仍被华为 `hw_usbvcom.sys` 串口驱动持有，libusb 后端拿不到接口；这不是协议握手缺失。公开资料里没有"首写前必须先发某个特定控制请求"的记载。
4. **现场 CDC 控制请求（`0x21/0x22` SET_CONTROL_LINE_STATE、`0x21/0x20` SET_LINE_CODING）STALL 是预期行为**：接口类是 FF/FF/FF vendor-specific，不是 CDC ACM，这些请求对它本来就无效；STALL 不代表"少了某个初始化请求"。
5. **没有检索到任何人用 WinUSB/libusb 直接 bulk 驱动 3609 的公开案例**。宿主机 raw bulk 挂起在参考实现中无先例可对照；唯一有应答记录的路径是 Win7 客机内串口链路（回 `0x55`）。

---

## 2. 本地源码逐项核查

### 2.1 96boards hisi-idt.py（`hikey970_v1.0` 祖先，本地副本 + 上游 GitHub 复核一致）

- **通道**：pyserial，`/dev/serial/by-id/...` 或 `-d` 指定 tty；115200 8N1，`dsrdtr=True, rtscts=True`，open `timeout=1`。
- **打开后首步**：无控制请求、无 USB reset、无 claim/set_configuration；直接构造 start 帧（`FE 00 FF 01 00 00 00 04 00 00 02 01` + CRC）发送。
- **缓冲/分片**：`MAX_DATA_LEN = 0x400`；一帧一次 `write`；无 ZLP；帧序 start → head → data×N → tail。
- **超时/重试**：start 0.01s ×10000 次；head 0.03s ×16；data 0.15s ×32；tail 继承 data 超时 ×16；ACK 判 `b'\xaa'`。
- **端点**：完全不感知端点号；端点由串口驱动隐藏。
- 上游：https://github.com/96boards-hikey/tools-images-hikey970 （`hikey970_v1.0` 分支 `hisi-idt.py`）

### 2.2 PotatoNV-crossplatform `imageflasher.py`（k970unlock Stage1 的直接派生源）

- **通道**：pyserial；`serial.tools.list_ports.comports()` 按 `VID=0x12D1, PID=0x3609` 枚举；115200，`dsrdtr=True, rtscts=True`，`timeout=1`。
- **打开后首步**：无控制请求/重置/claim；每帧发前 `reset_output_buffer()` + `reset_input_buffer()`。
- **缓冲/分片**：`MAX_DATA_LEN = 0x400`；head `FE 00 FF 01`、data `0xDA`、tail `0xED`；一帧一次 write。
- **超时**：head 0.09s；data 0.45s；tail 0.01s；应答非 `0xAA` 直接报错。
- 仓库：https://github.com/mashed-potatoes/PotatoNV-crossplatform

### 2.3 k970unlock.py（本地 `k970unlock.py`）

- **Stage 1（3609 BootROM）**：pyserial；**刻意** `rtscts=False, dsrdtr=False`（注释：开着硬件流控时一次停顿重试会楔死 Windows 串口驱动，恢复要重新短接）；`timeout=1, write_timeout=8`。
- **首步**：无控制请求/重置/claim；`raw_frame` 前清输入输出缓冲。
- **缓冲/分片**：`MAX_DATA = 0x400`；`ACK_TO=8.0s`；head 重试 4 次；data 重试 3 次；tail 超时 0.01s；镜像间间隔 1.5s；掉线 → 关端口等 2s 重开 → **重发整张镜像**（不续传半截）。
- **Stage 2（18D1:D00D 工厂 fastboot）**：pyusb/libusb；`usb.core.find(idVendor/idProduct)` → `set_configuration()` → 按方向扫描端点（不写死端点号）→ bulk write/read。这里才出现 set_configuration；无控制请求。
- 依赖分工（`requirements.txt`）：pyserial 给 BootROM 阶段，pyusb 给 fastboot 阶段。
- 仓库：https://github.com/nyvexis1/k970unlock

### 2.4 PotatoNV-next（本地 `pnv/` .NET 程序集字符串分析）

- `Potato.ImageFlasher.dll`：仅引用 `System.IO.Ports.SerialPort`（IDT/VCOM 上传阶段）。
- `Potato.Fastboot.dll`：LibUsbDotNet `ClaimInterface` / `OpenEndpointReader` / `OpenEndpointWriter`（**fastboot 阶段，不是 3609**）。
- 本地 `bootloaders/` 与发布包均无 `hisi970/` 目录。

### 2.5 Kirin-Tool `VcomFlasher.cs`（12D1:3609 同协议）

- **通道**：`System.IO.Ports.SerialPort`，115200，`Handshake=RequestToSend`，`DtrEnable=true`，Read/WriteTimeout=10000。
- **枚举**：WMI `Win32_PnPEntity` 匹配 `VID_12D1&PID_3609`，取括号内 COM 名。
- **打开后首步**：`SendStartFrame()`（固定 14B：`FE 00 FF 01 00 00 00 04 00 00 02 01 1D 0F`）→ `Task.Delay(50)`；无 USB 控制请求/reset/claim。
- **缓冲/分片**：`MAX_DATA_LEN=0x400`；head `FE`/data `DA`/tail `ED`；一帧一次 `WriteAsync`。
- **ACK**：应答校验被注释掉（接受任意应答/超时）。
- **exploit 路径**：head resend + `ExploitBootrom`；970 常量：xloader 起始 `0x2316D`，返回地址 `0x4DBC8`。
- 仓库：https://github.com/kethily-daniel/Kirin-Tool （只读参考许可）

### 2.6 Kirin-Tool `UsbDownloadService.cs`（**另一模式，不是 3609 IDT**）

- 匹配描述含 "DBAdapter Reserved Interface"，**9600 波特**；HDLC `0x7E` 帧 + `0x7D` 转义 + **CRC16-X25**；zlib 压缩；块大小 `0x20000`；命令字 head `0x41` / data `0x0F` / tail `0x43` / reboot `0x0A`/`0x32`。
- 与 3609 IDT 在协议族、波特率、帧头、CRC、压缩上**全部不同**，属设备已能暴露 USB Update 口之后的工厂下载协议；同样走 SerialPort，Read/WriteTimeout=5000。
- 结论：**9600 波特 HDLC 0x7E 帧与 12D1:3609 不是同一模式**，不能拿它的初始化/时序对照 3609。

### 2.7 kasnria001 KirinTool.ImageFlasher（C# 类库，本地 zip）

- `SerialPort`，115200，`DtrEnable/RtsEnable=true`，Read/WriteTimeout=1000；`MAX_DATA_LEN=0x400`；一帧一次 `Write`；`ReadByte` 取单字节 ACK；每帧后 `DiscardInBuffer/DiscardOutBuffer`；含 inquiry 帧 `0xCD`。
- 仓库：https://github.com/kasnria001/KirinTool.ImageFlasher

### 2.8 96boards 官方 `hikey_idt` 二进制（本地 ELF，19105B）

- 字符串仅见：`/dev/ttyUSB1`、`serial_port_open/read/write`、`Serial port open successfully!`、`Config name: %s`；**无 libusb/端点/控制请求/reset 任何符号**。纯串口程序。

### 2.9 huawei_kirin_toolkit（本地 zip）

- `usb/serial_comm.py`：VCOM（3609）与 DBAdapter 都走 pyserial；`usb/detector.py` 按端口描述识别模式；`usb/winusb.py` 是**未实现骨架**（`write_bulk` 仅 `return len(data)`，`read_bulk` 返回 `b""`）；fastboot 走 `fastboot.exe` 子进程。
- 仓库：https://github.com/FrgfA4ftfzTdfyyyr5f6tESD3/huawei_kirin_toolkit

---

## 3. 对照表

| 实现 | 通道 / 端点 | 打开后首步 | 缓冲 / 分片 | 超时 / 重试 | ZLP / 中断端点 | 对 WinUSB 的启示 |
|---|---|---|---|---|---|---|
| hisi-idt.py（96boards） | pyserial tty；端点不可见 | 无控制请求/reset/claim，直接发 start 帧 | `0x400`/帧；一帧一 write | start 0.01s×10000；head 0.03s×16；data 0.15s×32；tail 0.15s×16 | 无 ZLP；无中断 | 参考实现根本不碰 raw USB，raw bulk 无协议先例 |
| PotatoNV-crossplatform imageflasher.py | pyserial，按 VID/PID 枚举 | 无控制请求；每帧前清收发缓冲 | `0x400`/帧；一帧一 write | head 0.09s；data 0.45s；tail 0.01s | 无 ZLP；无中断 | 同上；缓冲清理动作在串口层，raw 层对应为读残留 |
| k970unlock.py Stage1 | pyserial，关硬件流控 | 无控制请求；每帧前清缓冲 | `0x400`/帧；一帧一 write | ACK_TO 8s；head×4；data×3；tail 0.01s；镜像间隔 1.5s；掉线重开整包重发 | 无 ZLP；无中断 | 长 ACK 容忍（8s）；流控关闭是刻意结论 |
| k970unlock.py Stage2（18D1:D00D） | pyusb/libusb，按方向扫描端点 | `set_configuration()` → 找端点 | bulk 传输；读 4096/512/0x100000 | 命令 20s/30s 超时 | 无 ZLP；无中断 | **只有 fastboot 设备才需要 libusb claim**；3609 不适用此套 |
| PotatoNV-next .NET | ImageFlasher=SerialPort；Fastboot=LibUsbDotNet | — | `0x400`/帧（VCOM 侧） | — | 无中断 | LibUsbDotNet claim 同样只用于 fastboot PID |
| Kirin-Tool VcomFlasher.cs | SerialPort，115200，RTS 握手，DTR 拉高 | 先发 start 帧 → 50ms；无控制请求/reset | `0x400`/帧；一帧一 WriteAsync | R/W 10000ms；ACK 校验被注释 | 无 ZLP；无中断 | DTR/RTS 线由串口代理；raw 层无对应物 |
| Kirin-Tool UsbDownloadService.cs | SerialPort，**9600**，DBAdapter 口 | 先发 handshake HDLC 帧 | 块 `0x20000`；zlib；HDLC 0x7E/X25 | R/W 5000ms；tail 超时按文件大小 35–180s | 无中断 | **不同模式，不可对照 3609** |
| kasnria001 ImageFlasher.cs | SerialPort，DTR/RTS true | 无控制请求；每帧后丢缓冲 | `0x400`/帧；含 inquiry `0xCD` | R/W 1000ms | 无 ZLP；无中断 | inquiry 帧 `0xCD` 是可试的会话触发变体（本地协议 review §4.2-D 已列） |
| hikey_idt 官方 ELF | Linux ttyUSB1；`serial_port_open/read/write` | 无 USB 层操作 | 配置文件定镜像+地址 | — | 无中断 | 官方工具同样走串口 |
| huawei_kirin_toolkit | VCOM/DBAdapter 走 SerialPort；winusb.py 为骨架；fastboot 走 exe | — | — | — | — | 其 WinUSB 层未实现，不能作为 raw bulk 参照 |
| **现场现状（Win11 + WinUSB）** | 0x01 OUT / 0x81 IN Bulk，64B | CreateFile/WinUsb_Initialize/ResetPipe OK；CDC 控制请求 STALL | 14B head 帧一次 WritePipe | 应用侧 3s 等待，written=0 | 设备仅 2 个 bulk，无中断 | 无参考实现对照；挂起最可能是绑定/会话层问题，见 §5 |

---

## 4. 网上检索记录（链接 + 要点）

### 4.1 3609 / 华为 COM 1.0 的工具与驱动定位

- Sigma v2.26.15 发布说明：设备须被系统识别为 `VID12D1 PID3609 (HUAWEI USB COM 1.0)` 才能用板级软件刷写。https://sigmakey.com/en/sigma-news/sigma-software-v.2.26.15/
- IDT v2.0.0.9 用户手册（PDF 快照）：片内方式下载即短接 BOOT_MODE/GND 强制进加载模式，PC 上显示 **USB 虚拟串口**；"手动进入强制加载模式时，设备管理器无法枚举出 HUAWEI USB COM 1.0" 列为故障场景。https://tools.persianrom.com/IDT/IDT_v2.0.0.9/IDT%20user%20manual.pdf
- ChimeraTool 文档：工厂模式（Factory Mode）即暴露 "HUAWEI USB COM 1.0" 串口；HarmonyOS 机型需 TP 改装线才出该串口，无串口则服务功能不可用。https://chimeratool.com/en/docs/huawei-enter-factory-mode ；https://chimeratool.com/fr/docs/huawei-harmonyos-support
- XDA 教程经验：必须单独安装华为 COM 驱动（与 ADB/fastboot 驱动不同），缺驱动时设备永远检测不到。http://www.shturl.cc/5ea77674fa74b09925792889bf518c4a
- 结论：公开工具链一致把 3609 当**虚拟串口**，未检索到 raw bulk/WinUSB 直连 3609 的案例、issue 或教程。

### 4.2 WinUSB / libusb 写超时与绑定机制（通用，非华为专属）

- Microsoft Learn `WinUsb_WritePipe`：`ERROR_IO_PENDING` 为重叠 I/O 进行中，须 `WinUsb_GetOverlappedResult`；`ERROR_SEM_TIMEOUT` 表示 USB 栈在完成前取消了写传输。https://learn.microsoft.com/en-us/windows/win32/api/winusb/nf-winusb-winusb_writepipe
- Microsoft Learn 管道策略：`PIPE_TRANSFER_TIMEOUT` 默认 **0 = 栈不超时、无限等待**；设非零才由主机控制器计时取消；队列等待不计入超时。https://learn.microsoft.com/en-us/windows-hardware/drivers/usbcon/winusb-functions-for-pipe-policy-modification
- Microsoft Learn 错误恢复：管道 stall 后须 `WinUsb_ResetPipe`（栈发 CLEAR_FEATURE ENDPOINT_HALT），重置完成前不要发新传输。https://learn.microsoft.com/en-ca/Windows-hardware/drivers/usbcon/how-to-recover-from-usb-pipe-errors
- Microsoft Learn 带宽分配：写传输以短包结束；**仅当传输长度恰为 wMaxPacketSize 整数倍时才需要 ZLP 显式结束**；栈不自动生成 ZLP，由客户端负责。14B head 帧为短包，不需要 ZLP。https://learn.microsoft.com/en-gb/windows-hardware/drivers/usbcon/usb-bandwidth-allocation
- libusb Windows 后端：接口未绑 WinUSB 时，`libusb_claim_interface` 返回 `LIBUSB_ERROR_NOT_SUPPORTED`；`kernel_driver_active` 在 Windows 上不可用。https://libusb.sourceforge.io/api-1.0/group__libusb__dev.html ；教程对照：https://vectree.io/c/libusb
- 未检索到"华为/海思设备首写前必须发某个 vendor 控制请求激活端点"的公开记载。

---

## 5. 现场现象归因

1. **libusb `set_configuration`/`claim` NOT_SUPPORTED**：接口仍由 `hw_usbvcom.sys`（串口类驱动）持有，libusb WinUSB 后端无法打开。属驱动绑定层问题；换 WinUSB 绑定（Zadig）是 claim 成功的前提，与协议无关。
2. **WinUSB `WritePipe(0x01,14B)` pending 3s、written=0**：
   - 所有参考实现都经串口驱动收发，raw bulk 路径无先例；固件这一侧的会话前置条件（对应串口层的 DTR/RTS/线路事件）由 `hw_usbvcom.sys` 代理，raw bulk 首包可能缺这层会话事件，固件不 ACK OUT 包。
   - 次可能：端点方向/管道策略未正确初始化，或接口句柄与原驱动残留句柄冲突。
   - 公开资料中**没有**"必须先发某个特定控制请求"的说法；现场已试的 CDC 类请求 STALL 符合预期（FF/FF/FF 非 CDC ACM），不要据此再拼凑 CDC 控制请求序列。
3. **宿主机 Win11 `hw_usbvcom` 2.0.5.0 `WriteFile` 超时**：该驱动为 2014/2015 年 Qualcomm 式串口驱动（INF 内 `QcomSerialPort` 命名），历史上有 Code 39/HVCI 记录；在 Win11 上串口通道能否正常工作本身存疑。Win7 客机是目前唯一有应答记录的环境（COM3 回 `0x55`，即首包被驱动/固件接收并做了校验）。
4. **端点号/长度假设**：现场 0x81 IN / 0x01 OUT 与描述一致；64B 为 FullSpeed bulk 最大包长。14B head 帧不触发 ZLP 条件；后续 `0x400` 数据帧在 64B 端点上由 USB 分包，协议帧边界由 `0xDA/seq/~seq/CRC` 界定，不依赖单包对齐。

## 6. 可执行建议（只读边界内的下一步）

1. **主路以 Win7 客机串口链路为准**：它是唯一观察到固件应答（`0x55`）的路径；宿主机 Win11 串口与 raw bulk 两条支线先搁置，不作为主验证通道。
2. **不在宿主机继续深挖 raw bulk/WinUSB 直连 3609**：无开源先例、无协议依据；继续投入的边际收益低。
3. 若后续仍要验证 WinUSB 通路，按顺序核对（均为先确认、后动作，动作前需用户确认）：
   - 设备管理器当前绑定的驱动名/服务名；记录原硬件 ID 与驱动，便于事后回退；
   - 接口绑 WinUSB 后再做 libusb claim（否则必然 NOT_SUPPORTED）；
   - `WinUsb_Initialize` 后先 `WinUsb_QueryPipe` 核对方向/最大包长；`AUTO_CLEAR_STALL`、`PIPE_TRANSFER_TIMEOUT` 策略按 MS 文档设置；
   - 不要重发 CDC 控制请求（已知 STALL、非本接口类）；
   - 事后在设备管理器回退驱动，恢复原 `hw_usbvcom.sys` 绑定。
4. 继续沿用既有协议纪律：HEAD 未回 `0xAA` 前不发 `0xDA` 数据帧；每次只改一个变量；先确认物理下载态（短接 testpoint、彻底掉电重进），再谈帧变体。
5. 补本地缺口：`hisi970` 三张 loader 镜像（xloader/uce/fastboot）及其 SHA-1 核验，未备齐前不做真实上传。

## 7. 未能核实项

- 未逆向华为工厂工具 `IDT.exe` / `DownloadBoot.dll`（仅有 strings），无法确认其内部是直接 bulk 还是经串口端口；本调研不覆盖二进制内部调用。
- 未取到 3609 在 Linux 下 `qcserial`/`usbserial` 内核枚举与绑定的现场记录。
- 970 BootROM 是否对 raw bulk 首包存在未公开的会话前置要求，无 970 BootROM 反汇编可证；§5-2 的"会话事件缺失"为基于串口驱动架构的推断，不是已证结论。
- 未检索到 12D1:3609 相关的 GitHub issue 原文（公开 issue 库中未见同现象报告）；4.2 节为 WinUSB/libusb 通用机制依据。
